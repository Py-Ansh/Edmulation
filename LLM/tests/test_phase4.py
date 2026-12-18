"""Phase 4 tests: examples verification, retrieval, search provider, and visual playground."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from LLM.libraries import inject_security_and_libraries
from LLM.main import app
from LLM.research.search import (
    DuckDuckGoWikipediaSearchProvider,
    NoOpSearchProvider,
    get_search_provider,
)
from LLM.research.stage1 import run_stage1
from LLM.retrieval import load_examples, retrieve_closest_examples
from LLM.schemas import KnowledgeBrief, Stage2Output
from LLM.stage2 import run_stage2
from LLM.tests.test_phase1 import FakeLLMClient, _valid_brief_dict
from LLM.tests.test_phase2 import _valid_stage2_html
from LLM.validator import PlaywrightValidator, ValidationResult


class Phase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validator = PlaywrightValidator(wait_ms=500)

    def test_all_three_examples_validate_schemas_and_pass_playwright(self) -> None:
        examples = load_examples()
        self.assertEqual(len(examples), 3)
        filenames = {ex.filename for ex in examples}
        self.assertEqual(
            filenames,
            {"simple_pendulum.json", "projectile_motion.json", "acid_base_titration.json"},
        )

        # Confirm all 3 user-updated examples validate cleanly and pass Playwright.
        for ex in examples:
            KnowledgeBrief.model_validate(ex.brief)
            Stage2Output.model_validate(ex.output)
            final_html, chosen = inject_security_and_libraries(
                ex.output["html"], ex.output["libraries"]
            )
            res = self.validator.validate(final_html, chosen)
            self.assertTrue(
                res.ok,
                f"Example {ex.filename} failed Playwright validation: {res.errors}",
            )

    def test_retrieval_returns_two_closest_and_supports_drop_in_files(self) -> None:
        chem_hits = retrieve_closest_examples("acid base pH titration neutralization", k=2)
        self.assertEqual(len(chem_hits), 2)
        self.assertEqual(chem_hits[0].filename, "acid_base_titration.json")

        proj_hits = retrieve_closest_examples("projectile launch parabola bounce", k=2)
        self.assertEqual(len(proj_hits), 2)
        self.assertEqual(proj_hits[0].filename, "projectile_motion.json")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for src in Path(load_examples()[0].filename).parent.glob("*.json"):
                pass
            # Copy one existing example + drop in a brand new optics file.
            pendulum = load_examples()[2]
            (tmp / "pendulum.json").write_text(
                json.dumps(
                    {
                        "topic": pendulum.topic,
                        "keywords": list(pendulum.keywords),
                        "brief": pendulum.brief,
                        "output": pendulum.output,
                    }
                ),
                encoding="utf-8",
            )
            (tmp / "snells_law.json").write_text(
                json.dumps(
                    {
                        "topic": "Snell's Law Optics",
                        "keywords": ["optics", "refraction", "snell", "light", "prism"],
                        "brief": {"summary": "Light bending across refractive index boundary", "core_theory": "n1 sin(theta1) = n2 sin(theta2)"},
                        "output": {"libraries": ["katex"]},
                    }
                ),
                encoding="utf-8",
            )
            hits = retrieve_closest_examples("optics refraction snell", k=2, examples_dir=tmp)
            self.assertEqual(hits[0].filename, "snells_law.json")

    def test_stage1_and_stage2_prompt_flow_without_external_examples(self) -> None:
        fake = FakeLLMClient([json.dumps(_valid_brief_dict()), _valid_stage2_html()])
        s1 = run_stage1("pendulum oscillation", client=fake)
        self.assertIn("===BRIEF_JSON===", fake.calls[0]["system"])
        self.assertIn("===DETAILED_PROMPT===", fake.calls[0]["system"])

        run_stage2(brief=s1.brief, client=fake)
        stage2_prompt = fake.calls[1]["messages"][0]["content"]
        # Stage 2 consumes Stage 1's detailed_prompt directly with zero external example HTML.
        self.assertIn("# Build a Complete Simple Pendulum Simulator", stage2_prompt)
        self.assertNotIn("Projectile Motion Lab", stage2_prompt)
        self.assertNotIn("Acid-Base Titration Lab", stage2_prompt)

    def test_search_provider_disabled_by_default_and_pluggable(self) -> None:
        with patch.dict(os.environ, {"ENABLE_WEB_SEARCH": "false"}, clear=False):
            self.assertIsInstance(get_search_provider(), NoOpSearchProvider)

        with patch.dict(os.environ, {"ENABLE_WEB_SEARCH": "true"}, clear=False):
            provider = get_search_provider()
            self.assertIsInstance(provider, DuckDuckGoWikipediaSearchProvider)

        # Verify deduplication and resilient error handling.
        provider = DuckDuckGoWikipediaSearchProvider()
        with patch.object(
            provider,
            "_search_wikipedia",
            return_value=[
                type("R", (), {"title": "W", "url": "https://en.wikipedia.org/wiki/Pendulum", "snippet": "Wiki snippet"})()
            ],
        ), patch.object(
            provider,
            "_search_duckduckgo",
            return_value=[
                type("R", (), {"title": "W dup", "url": "https://en.wikipedia.org/wiki/Pendulum", "snippet": "Dup"})(),
                type("R", (), {"title": "DDG", "url": "https://example.org/pendulum", "snippet": "DDG snippet"})(),
            ],
        ):
            results = provider.search("pendulum", max_results=5)
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0].title, "W")
            self.assertEqual(results[1].title, "DDG")

    def test_playground_page_served_with_safe_iframe_sandbox(self) -> None:
        client = TestClient(app)
        res = client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/html", res.headers["content-type"])
        self.assertIn('sandbox="allow-scripts"', res.text)
        self.assertNotIn("allow-same-origin", res.text)
        self.assertIn("/research", res.text)
        self.assertIn("/generate", res.text)
        self.assertIn("/edit", res.text)
        self.assertIn('id="imageInput"', res.text)
        self.assertIn('id="editInput"', res.text)

    def test_gemma_client_retries_transient_503_and_falls_back(self) -> None:
        from LLM.client import GemmaClient

        calls: list[str] = []

        class FakeModels:
            def generate_content(self, *, model, contents, config):
                calls.append(model)
                if model == "gemma-4-31b-it":
                    raise RuntimeError("503 UNAVAILABLE: This model is currently experiencing high demand.")
                return type("Resp", (), {"text": '{"ok": true}'})()

        client = GemmaClient(
            api_key="test-key",
            model="gemma-4-31b-it",
            fallback_models=("gemma-4-26b-a4b-it",),
            max_retries=2,
        )
        client._client = type("FakeGenAI", (), {"models": FakeModels()})()

        with patch("LLM.client.time.sleep"):
            out = client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        self.assertEqual(out, '{"ok": true}')
        self.assertEqual(calls, ["gemma-4-31b-it", "gemma-4-31b-it", "gemma-4-26b-a4b-it"])

    def test_gemini_client_sets_high_thinking_config(self) -> None:
        from LLM.client import GemmaClient

        seen_configs = []

        class FakeModels:
            def generate_content(self, *, model, contents, config):
                seen_configs.append((model, getattr(config, "thinking_config", None)))
                return type("Resp", (), {"text": "ok"})()

        gemini_client = GemmaClient(
            api_key="test-key",
            model="gemini-3.5-flash-lite",
            fallback_models=(),
            thinking_level="HIGH",
        )
        gemini_client._client = type("FakeGenAI", (), {"models": FakeModels()})()
        gemini_client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        gemma_client = GemmaClient(
            api_key="test-key",
            model="gemma-4-31b-it",
            fallback_models=(),
            thinking_level="HIGH",
        )
        gemma_client._client = type("FakeGenAI", (), {"models": FakeModels()})()
        gemma_client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        self.assertEqual(seen_configs[0][0], "gemini-3.5-flash-lite")
        self.assertIsNotNone(seen_configs[0][1])
        self.assertEqual(str(seen_configs[0][1].thinking_level).split(".")[-1].upper(), "HIGH")
        self.assertEqual(seen_configs[1][0], "gemma-4-31b-it")
        self.assertIsNone(seen_configs[1][1])

    def test_config_loads_four_api_keys_and_good_models_first(self) -> None:
        from LLM.config import get_settings

        env = {
            "GEMINI_API_KEY": "key-alpha",
            "GEMINI_API_KEY_2": "key-beta",
            "GEMINI_API_KEY_3": "key-gamma",
            "GEMINI_API_KEY_4": "key-delta",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = get_settings()

        self.assertEqual(
            settings.gemini_api_keys,
            ("key-alpha", "key-beta", "key-gamma", "key-delta"),
        )
        self.assertEqual(settings.model_name, "frontend-selected")
        self.assertEqual(settings.fallback_models, ())

    def test_client_rotates_all_keys_on_good_model_before_falling_back_to_flash_lite(self) -> None:
        from LLM.client import GemmaClient

        attempts: list[tuple[str, str]] = []

        class MockModels:
            def __init__(self, key_label: str) -> None:
                self.key_label = key_label

            def generate_content(self, *, model, contents, config):
                attempts.append((model, self.key_label))
                if model == "gemini-4-hydrogen" and self.key_label == "k1":
                    raise RuntimeError("503 UNAVAILABLE: high demand")
                if model == "gemini-4-hydrogen" and self.key_label == "k2":
                    return type("Resp", (), {"text": "hydrogen-k2-ok"})()
                raise RuntimeError("unexpected model fallback")

        client = GemmaClient(
            api_keys=("k1", "k2", "k3", "k4"),
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
            max_retries=1,
        )
        client._clients_by_key = {
            k: type("MockGenAI", (), {"models": MockModels(k)})()
            for k in ("k1", "k2", "k3", "k4")
        }

        out = client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)
        self.assertEqual(out, "hydrogen-k2-ok")
        self.assertEqual(
            attempts,
            [("gemini-4-hydrogen", "k1"), ("gemini-4-hydrogen", "k2")],
        )

        # Also prove flash-lite runs ONLY after good models fail across all configured keys.
        full_trace: list[tuple[str, str]] = []

        class EscalatingModels:
            def __init__(self, key_label: str) -> None:
                self.key_label = key_label

            def generate_content(self, *, model, contents, config):
                full_trace.append((model, self.key_label))
                if model != "gemini-3.5-flash-lite":
                    raise RuntimeError("429 RESOURCE_EXHAUSTED: busy")
                return type("Resp", (), {"text": f"lite-{self.key_label}"})()

        client2 = GemmaClient(
            api_keys=("k1", "k2"),
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
            max_retries=1,
        )
        client2._clients_by_key = {
            k: type("MockGenAI", (), {"models": EscalatingModels(k)})()
            for k in ("k1", "k2")
        }
        out2 = client2.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)
        self.assertEqual(out2, "lite-k1")
        self.assertEqual(
            full_trace,
            [
                ("gemini-4-hydrogen", "k1"),
                ("gemini-4-hydrogen", "k2"),
                ("gemini-3.6-flash", "k1"),
                ("gemini-3.6-flash", "k2"),
                ("gemini-3.8-flash", "k1"),
                ("gemini-3.8-flash", "k2"),
                ("gemini-3.5-flash-lite", "k1"),
            ],
        )

    def test_playwright_errors_saved_in_sqlite_and_injected_into_stage2_prompts(self) -> None:
        from LLM.error_memory import get_top_error_pitfalls

        brief = KnowledgeBrief.model_validate(_valid_brief_dict())
        good_html = _valid_stage2_html()

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "errors.db"
            fail_validator = type(
                "FailOnceValidator",
                (),
                {
                    "calls": 0,
                    "validate": lambda self, html, libs: (
                        setattr(self, "calls", self.calls + 1),
                        ValidationResult(
                            ok=self.calls > 2,
                            errors=["Uncaught pageerror: ReferenceError: ctx is not defined | at render2D (about:blank:394:48)"],
                        )
                        if self.calls <= 2
                        else ValidationResult(ok=True),
                    )[1],
                },
            )()

            fake1 = FakeLLMClient([good_html, good_html, good_html])
            res1 = run_stage2(brief=brief, client=fake1, validator=fail_validator, max_attempts=3, db_path=db_path)
            self.assertEqual(res1.attempts, 3)

            pitfalls = get_top_error_pitfalls(limit=5, db_path=db_path)
            self.assertEqual(len(pitfalls), 1)
            self.assertEqual(pitfalls[0]["occurrence_count"], 2)
            self.assertIn("ReferenceError: ctx is not defined", pitfalls[0]["error_signature"])

            # Next run automatically injects recorded SQLite pitfalls into Stage 2 prompt.
            fake2 = FakeLLMClient([good_html])
            pass_validator = type("PassValidator", (), {"validate": lambda self, html, libs: ValidationResult(ok=True)})()
            run_stage2(brief=brief, client=fake2, validator=pass_validator, max_attempts=2, db_path=db_path)
            injected_prompt = fake2.calls[0]["messages"][0]["content"]
            self.assertIn("PAST PLAYWRIGHT VALIDATION PITFALLS", injected_prompt)
            self.assertIn("[seen 2x]", injected_prompt)
            self.assertIn("ReferenceError: ctx is not defined", injected_prompt)

            # Verify GET /errors reads the DB cleanly.
            with patch.dict(os.environ, {"PLAYWRIGHT_ERROR_DB_PATH": str(db_path)}):
                res_api = TestClient(app).get("/errors")
                self.assertEqual(res_api.status_code, 200)
                self.assertEqual(res_api.json()["pitfalls"][0]["occurrence_count"], 2)

    def test_image_upload_passed_to_stage1_and_generate_endpoints(self) -> None:
        import base64
        from LLM.main import get_html_validator, get_llm_client

        # 1x1 transparent PNG bytes
        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        png_b64 = base64.b64encode(png_bytes).decode("ascii")
        brief_json = json.dumps(_valid_brief_dict())
        stage2_html = _valid_stage2_html()

        fake = FakeLLMClient([brief_json, brief_json, stage2_html])
        pass_validator = type("PassValidator", (), {"validate": lambda self, html, libs: ValidationResult(ok=True)})()
        app.dependency_overrides[get_llm_client] = lambda: fake
        app.dependency_overrides[get_html_validator] = lambda: pass_validator
        try:
            client = TestClient(app)
            res_research = client.post(
                "/research",
                json={"topic": "", "image": {"mime_type": "image/png", "data": f"data:image/png;base64,{png_b64}"}},
            )
            self.assertEqual(res_research.status_code, 200)
            self.assertIn("UPLOADED REFERENCE IMAGE", fake.calls[0]["messages"][0]["content"])
            self.assertEqual(fake.calls[0]["messages"][0]["images"][0]["mime_type"], "image/png")

            res_gen = client.post(
                "/generate",
                json={"topic": "Explain pendulum diagram", "image": {"mime_type": "image/png", "data": png_b64}},
            )
            self.assertEqual(res_gen.status_code, 200)
            self.assertEqual(fake.calls[1]["messages"][0]["images"][0]["mime_type"], "image/png")
            # Stage 2 receives Stage 1's blueprint without re-sending image binary.
            self.assertNotIn("images", fake.calls[2]["messages"][0])

            # Reject invalid mime type cleanly.
            bad_mime = client.post(
                "/research",
                json={"topic": "pendulum", "image": {"mime_type": "image/svg+xml", "data": png_b64}},
            )
            self.assertEqual(bad_mime.status_code, 422)
        finally:
            app.dependency_overrides.clear()

        # Verify GemmaClient encodes image bytes into Google GenAI Part.from_bytes parts.
        from LLM.client import GemmaClient

        seen_parts = []

        class MultimodalFakeModels:
            def generate_content(self, *, model, contents, config):
                seen_parts.append(list(contents[0].parts))
                return type("Resp", (), {"text": "analyzed"})()

        gemma = GemmaClient(api_key="test-key", model="gemini-4-hydrogen", fallback_models=())
        gemma._client = type("FakeGenAI", (), {"models": MultimodalFakeModels()})()
        out = gemma.generate(
            "sys",
            [{"role": "user", "content": "Explain", "images": [{"mime_type": "image/png", "data": png_b64}]}],
        )
        self.assertEqual(out, "analyzed")
        self.assertEqual(len(seen_parts[0]), 2)
        self.assertEqual(seen_parts[0][1].inline_data.mime_type, "image/png")
        self.assertEqual(seen_parts[0][1].inline_data.data, png_bytes)

    def test_edit_simulation_text_only_endpoint_updates_and_validates_html(self) -> None:
        from LLM.main import get_html_validator, get_llm_client

        initial_html, _ = inject_security_and_libraries(_valid_stage2_html(), ["chartjs", "katex"])
        edited_raw = (
            "<!DOCTYPE html><html><head><title>Edited Pendulum</title></head>"
            "<body><h1>Edited Gold Pendulum</h1><canvas id='sim'></canvas>"
            "<script>const color = 'gold';</script></body></html>"
        )
        fake = FakeLLMClient([edited_raw])
        pass_validator = type("PassValidator", (), {"validate": lambda self, html, libs: ValidationResult(ok=True)})()
        app.dependency_overrides[get_llm_client] = lambda: fake
        app.dependency_overrides[get_html_validator] = lambda: pass_validator
        try:
            with tempfile.TemporaryDirectory() as tmpdir, patch.dict(
                os.environ, {"PLAYWRIGHT_ERROR_DB_PATH": str(Path(tmpdir) / "edit_errors.db")}
            ):
                client = TestClient(app)
                res = client.post(
                    "/edit?debug=true",
                    json={
                        "instruction": "Make the pendulum bob gold",
                        "current_html": initial_html,
                        "title": "Simple Pendulum",
                        "explanation": "Updated pendulum",
                        "equations": ["\\theta'' = -\\frac{g}{L}\\sin\\theta"],
                        "libraries": ["chartjs", "katex"],
                    },
                )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertIn("Edited Gold Pendulum", body["html"])
            self.assertIn("Content-Security-Policy", body["html"])
            self.assertNotIn("images", fake.calls[0]["messages"][0])
            sent_prompt = fake.calls[0]["messages"][0]["content"]
            self.assertIn("Make the pendulum bob gold", sent_prompt)
            # Server-injected sim-helpers boilerplate was stripped before sending current_html to LLM.
            self.assertNotIn("function rk4(", sent_prompt)
            self.assertEqual(body["attempt_logs"][0]["stage"], "stage2_edit_validate")
            self.assertTrue(body["attempt_logs"][0]["ok"])
        finally:
            app.dependency_overrides.clear()

    def test_render_mode_2d_3d_and_edit_preservation(self) -> None:
        from LLM.libraries import inject_security_and_libraries
        from LLM.research.stage1 import build_stage1_system_prompt, run_stage1
        from LLM.stage2 import build_stage2_system_prompt, run_stage2, run_stage2_edit
        from LLM.validator import PlaywrightValidator

        # 1. Stage 1 prompts & library hygiene per render_mode
        p2d = build_stage1_system_prompt("2d")
        p3d = build_stage1_system_prompt("3d")
        pboth = build_stage1_system_prompt("both")
        self.assertIn("NO Three.js, NO WebGL", p2d)
        self.assertIn("3D-Only Mode", p3d)
        self.assertIn("## 7. Isolated Synced 2D Scientific Canvas Blueprint", pboth)

        brief_2d = _valid_brief_dict()
        brief_2d["recommended_libraries"] = ["threejs", "chartjs", "katex"]
        brief_2d["detailed_prompt"] = (
            "## 1. Architecture\n2D Pure Canvas\n## 2. UI Layout\nDock\n"
            "## 3. 2D Scene\nWorld bounds [-2, 2]\n## 4. 2D Apparatus\n" + ("Vector details. " * 90)
            + "\n## 5. Physics\nRK4\n## 6. Parameters\n8 presets\n"
            "## 7. Telemetry\nBelow viewport\n## 8. 4 Real-Time Graphs\nCharts\n## 9. KaTeX\nEqs\n## 10. Checks\nHiDPI"
        )
        fake_2d_html = (
            "<!DOCTYPE html><html><head><title>2D Pendulum</title></head>"
            "<body><div class='viewport-stage' style='width:600px;height:340px;'>"
            "<canvas id='view-2d' width='600' height='340'></canvas></div>"
            "<div id='eq'>$$T = 2\\pi\\sqrt{L/g}$$</div>"
            "<script>const c=document.getElementById('view-2d');const ctx=c.getContext('2d');"
            "ctx.fillStyle='#080a0f';ctx.fillRect(0,0,600,340);"
            "ctx.fillStyle='#38bdf8';ctx.beginPath();ctx.arc(300,200,20,0,Math.PI*2);ctx.fill();"
            "renderMathInElement(document.getElementById('eq'));</script></body></html>"
        )
        fake = FakeLLMClient([json.dumps(brief_2d), fake_2d_html])
        s1 = run_stage1("simple pendulum", client=fake, render_mode="2d")
        self.assertEqual(s1.brief.render_mode, "2d")
        self.assertNotIn("threejs", s1.brief.recommended_libraries)

        s2 = run_stage2(brief=s1.brief, client=fake, validator=PlaywrightValidator(wait_ms=300), render_mode="2d")
        self.assertEqual(s2.output.render_mode, "2d")
        self.assertNotIn("threejs", s2.output.libraries)
        self.assertNotIn('type="importmap"', s2.output.html)

        # 2. run_stage2_edit on 2D-only simulation preserves 2D mode without adding Three.js
        edited_2d_html = fake_2d_html.replace("#38bdf8", "#22c55e")
        fake_edit = FakeLLMClient([edited_2d_html])
        edit_res = run_stage2_edit(
            current_html=s2.output.html,
            instruction="Make the bob emerald green",
            client=fake_edit,
            libraries=s2.output.libraries,
            validator=PlaywrightValidator(wait_ms=300),
        )
        self.assertEqual(edit_res.output.render_mode, "2d")
        self.assertNotIn("threejs", edit_res.output.libraries)
        self.assertNotIn('type="importmap"', edit_res.output.html)
        self.assertIn("HIGH-DPI 2D SCIENTIFIC CANVAS", fake_edit.calls[0]["system"])

        # 3. 3D-only system prompt forbids 2D canvas toggle
        s2_3d_sys = build_stage2_system_prompt(render_mode="3d")
        self.assertIn("DO NOT create `#view-2d`", s2_3d_sys)
        self.assertNotIn("SYNCED 2D CANVAS", s2_3d_sys)


if __name__ == "__main__":
    unittest.main()

