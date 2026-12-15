"""Phase 2 unit tests for library catalog, CSP/tag injection, Stage 2, and /generate."""

import json
import unittest
from urllib.parse import urlparse

from fastapi.testclient import TestClient

from LLM.libraries import (
    LIBRARY_CATALOG,
    inject_security_and_libraries,
    render_catalog_prompt,
)
from LLM.main import app, get_html_validator, get_llm_client
from LLM.schemas import KnowledgeBrief
from LLM.stage2 import run_stage2
from LLM.tests.test_phase1 import FakeLLMClient, _valid_brief_dict
from LLM.validator import ValidationResult


def _valid_stage2_dict(html: str | None = None) -> dict:
    sample_html = html or (
        "<!DOCTYPE html><html><head><title>Pendulum</title></head>"
        "<body><h1>Pendulum</h1><canvas id='sim'></canvas>"
        "<script>const s = setupCanvas('sim');</script></body></html>"
    )
    return {
        "title": "Simple Pendulum Simulation",
        "explanation": "Interactive nonlinear pendulum solved with RK4.",
        "equations": [r"\frac{d^2\theta}{dt^2} = -\frac{g}{L}\sin(\theta)"],
        "libraries": ["chartjs", "katex", "unknown_extra"],
        "html": sample_html,
    }


class Phase2Tests(unittest.TestCase):
    def test_catalog_pins_versions_and_allowed_hosts(self) -> None:
        expected = {"chartjs", "matterjs", "katex", "threejs", "mathjs", "p5js", "d3", "plotly"}
        self.assertEqual(set(LIBRARY_CATALOG.keys()), expected)

        allowed_hosts = {"cdn.jsdelivr.net", "cdnjs.cloudflare.com"}
        for name, spec in LIBRARY_CATALOG.items():
            for asset in (*spec.scripts, *spec.styles):
                parsed = urlparse(asset.url)
                self.assertIn(parsed.netloc, allowed_hosts, f"{name} has disallowed host")
                self.assertNotIn("latest", asset.url.lower(), f"{name} must pin exact version")
                self.assertTrue(asset.sri.startswith("sha384-"), f"{name} missing SRI hash")

    def test_render_catalog_prompt_includes_globals_and_snippets(self) -> None:
        text = render_catalog_prompt()
        for spec in LIBRARY_CATALOG.values():
            self.assertIn(spec.name, text)
            self.assertIn(spec.global_name, text)

    def test_strip_external_tags_and_inject_csp_and_helpers(self) -> None:
        rogue_html = (
            "<!DOCTYPE html><html><head>"
            '<meta http-equiv="Content-Security-Policy" content="default-src *">'
            '<script src="https://evil.example.com/steal.js"></script>'
            '<link rel="stylesheet" href="https://evil.example.com/bad.css">'
            "</head><body><div id='app'>Hi</div></body></html>"
        )
        final_html, chosen = inject_security_and_libraries(
            rogue_html, ["chartjs", "katex", "madeup_lib"]
        )
        self.assertEqual(chosen, ["chartjs", "katex"])
        self.assertNotIn("evil.example.com", final_html)
        self.assertNotIn("default-src *", final_html)
        self.assertIn("connect-src 'none'", final_html)
        self.assertIn("form-action 'none'", final_html)
        self.assertIn("frame-src 'none'", final_html)
        self.assertIn("https://cdn.jsdelivr.net", final_html)
        # Only cdn.jsdelivr.net is used by chartjs+katex, so cdnjs must not be whitelisted.
        self.assertNotIn("cdnjs.cloudflare.com", final_html)
        self.assertIn("chart.js@4.4.7", final_html)
        self.assertIn("katex@0.16.11/dist/katex.min.css", final_html)
        self.assertIn('id="sim-helpers"', final_html)
        self.assertIn("function rk4(", final_html)

    def test_csp_with_no_libraries_allows_no_external_hosts(self) -> None:
        final_html, chosen = inject_security_and_libraries("<canvas id='c'></canvas>", [])
        self.assertEqual(chosen, [])
        self.assertIn("font-src 'none';", final_html)
        self.assertNotIn("cdn.jsdelivr.net", final_html)
        self.assertIn("<html", final_html.lower())

    def test_stage2_retries_once_on_bad_json_and_uses_temp_02(self) -> None:
        brief = KnowledgeBrief.model_validate(_valid_brief_dict())
        bad_stage2 = {"title": "Incomplete"}  # missing required fields
        fake = FakeLLMClient([json.dumps(bad_stage2), json.dumps(_valid_stage2_dict())])

        res = run_stage2(brief=brief, client=fake)
        self.assertEqual(res.attempts, 2)
        self.assertEqual(fake.calls[0]["temperature"], 0.2)
        self.assertEqual(res.output.libraries, ["chartjs", "katex"])
        self.assertIn("Content-Security-Policy", res.output.html)

    def test_generate_endpoint_default_and_debug_modes(self) -> None:
        brief_json = json.dumps(_valid_brief_dict())
        stage2_json = json.dumps(_valid_stage2_dict())

        # Run once with debug=false, once with debug=true
        fake = FakeLLMClient([brief_json, stage2_json, brief_json, stage2_json])
        app.dependency_overrides[get_llm_client] = lambda: fake
        app.dependency_overrides[get_html_validator] = lambda: type(
            "PassValidator", (), {"validate": lambda self, html, libs: ValidationResult(ok=True)}
        )()
        try:
            client = TestClient(app)
            res_default = client.post("/generate", json={"topic": "simple pendulum"})
            self.assertEqual(res_default.status_code, 200)
            body = res_default.json()
            self.assertEqual(set(body.keys()), {"title", "explanation", "equations", "libraries", "html"})
            self.assertEqual(body["libraries"], ["chartjs", "katex"])

            res_debug = client.post("/generate?debug=true", json={"topic": "simple pendulum"})
            self.assertEqual(res_debug.status_code, 200)
            dbg = res_debug.json()
            self.assertIn("brief", dbg)
            self.assertIn("attempt_logs", dbg)
            self.assertEqual(len(dbg["attempt_logs"]), 2)
        finally:
            app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()

