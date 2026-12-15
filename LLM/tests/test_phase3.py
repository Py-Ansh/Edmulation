"""Phase 3 tests: real Playwright browser validation + 3-attempt auto-repair loop."""

import json
import unittest

from fastapi.testclient import TestClient

from LLM.libraries import inject_security_and_libraries
from LLM.main import app, get_html_validator, get_llm_client
from LLM.schemas import KnowledgeBrief
from LLM.stage2 import Stage2BuildError, run_stage2
from LLM.tests.test_phase1 import FakeLLMClient, _valid_brief_dict
from LLM.validator import PlaywrightValidator, ValidationResult


def _good_html() -> str:
    body = """<!DOCTYPE html>
<html lang="en">
<head><title>Valid Sim</title></head>
<body>
  <div id="eq">$$E = mc^2$$</div>
  <canvas id="sim" width="300" height="200"></canvas>
  <canvas id="chart" width="300" height="200"></canvas>
  <script>
    window.addEventListener('DOMContentLoaded', () => {
      if (typeof renderMathInElement === 'function') {
        renderMathInElement(document.getElementById('eq'), {
          delimiters: [{left: '$$', right: '$$', display: true}]
        });
      }
      const c = setupCanvas('sim', { width: 300, height: 200 });
      c.clear('#ffffff');
      c.ctx.fillStyle = '#2563eb';
      c.ctx.fillRect(40, 40, 80, 80);
      const plot = createLinePlot('chart', { xLabel: 't', yLabel: 'y' });
      plot.push(0, [1]);
      plot.push(1, [2]);
    });
  </script>
</body>
</html>"""
    html, _ = inject_security_and_libraries(body, ["chartjs", "katex"])
    return html


class Phase3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validator = PlaywrightValidator(wait_ms=400)

    def test_playwright_accepts_valid_page(self) -> None:
        res = self.validator.validate(_good_html(), ["chartjs", "katex"])
        self.assertTrue(res.ok, f"Expected valid HTML to pass, got errors: {res.errors}")
        self.assertEqual(res.page_errors, [])
        self.assertEqual(res.console_errors, [])
        self.assertEqual(res.missing_globals, [])

    def test_playwright_catches_js_error_raw_katex_and_blank_canvas(self) -> None:
        bad_body = """<!DOCTYPE html><html><head></head><body>
          <div id="eq">$$x^2 + y^2 = r^2$$</div>
          <canvas id="sim" width="300" height="200"></canvas>
          <script>undefinedFunctionCall();</script>
        </body></html>"""
        html, _ = inject_security_and_libraries(bad_body, ["katex"])
        res = self.validator.validate(html, ["katex"])
        self.assertFalse(res.ok)
        joined = "\n".join(res.errors)
        self.assertIn("pageerror", joined)
        self.assertIn("$$", joined)
        self.assertIn("blank", joined.lower())

    def test_playwright_catches_csp_blocked_fetch(self) -> None:
        net_body = """<!DOCTYPE html><html><head></head><body>
          <canvas id="sim" width="300" height="200"></canvas>
          <script>
            const c = setupCanvas('sim', { width: 300, height: 200 });
            c.ctx.fillStyle = '#111'; c.ctx.fillRect(10, 10, 50, 50);
            fetch('https://example.com/data.json').catch(() => {});
          </script>
        </body></html>"""
        html, _ = inject_security_and_libraries(net_body, [])
        res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        self.assertTrue(res.console_errors, "Expected CSP console.error when fetch() is attempted")

    def test_playwright_catches_nan_in_readout_or_slider_interaction(self) -> None:
        nan_body = """<!DOCTYPE html><html><head></head><body>
          <canvas id="sim" width="300" height="200"></canvas>
          <input id="sl" type="range" min="0" max="10" value="5" />
          <div id="out">5.00 m</div>
          <script>
            const c = setupCanvas('sim', { width: 300, height: 200 });
            c.ctx.fillStyle = '#38bdf8'; c.ctx.fillRect(20, 20, 60, 60);
            document.getElementById('sl').addEventListener('input', () => {
              document.getElementById('out').textContent = 'NaN m';
            });
          </script>
        </body></html>"""
        html, _ = inject_security_and_libraries(nan_body, [])
        res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        self.assertTrue(any("NaN" in err for err in res.errors))

    def test_repair_loop_recovers_on_second_attempt_reusing_brief(self) -> None:
        brief = KnowledgeBrief.model_validate(_valid_brief_dict())
        broken_stage2 = {
            "title": "Broken",
            "explanation": "Has JS bug",
            "equations": ["x=1"],
            "libraries": ["chartjs", "katex"],
            "html": "<!DOCTYPE html><html><body><canvas id='c' width='300' height='200'></canvas><script>oops();</script></body></html>",
        }
        fixed_stage2 = {
            "title": "Fixed",
            "explanation": "Works cleanly",
            "equations": ["E=mc^2"],
            "libraries": ["chartjs", "katex"],
            "html": _good_html(),
        }

        fake = FakeLLMClient([json.dumps(broken_stage2), json.dumps(fixed_stage2)])
        res = run_stage2(brief=brief, client=fake, validator=self.validator, max_attempts=3)
        self.assertEqual(res.attempts, 2)
        self.assertEqual(len(fake.calls), 2)
        # Verify Playwright errors were sent back in the repair prompt.
        repair_prompt = fake.calls[1]["messages"][-1]["content"]
        self.assertIn("pageerror", repair_prompt)

    def test_generate_returns_clean_error_json_after_3_failed_attempts(self) -> None:
        brief_json = json.dumps(_valid_brief_dict())
        bad_stage2 = json.dumps(
            {
                "title": "Always Broken",
                "explanation": "Still broken",
                "equations": ["x=1"],
                "libraries": ["katex"],
                "html": "<!DOCTYPE html><html><body><div>$$unrendered$$</div></body></html>",
            }
        )
        # 1 Stage 1 call + 3 Stage 2 calls (brief reused, Stage 1 NOT retried).
        fake = FakeLLMClient([brief_json, bad_stage2, bad_stage2, bad_stage2])
        fail_validator = type(
            "FailValidator",
            (),
            {"validate": lambda self, html, libs: ValidationResult(ok=False, errors=["canvas is blank"])},
        )()

        app.dependency_overrides[get_llm_client] = lambda: fake
        app.dependency_overrides[get_html_validator] = lambda: fail_validator
        try:
            client = TestClient(app)
            res = client.post("/generate?debug=true", json={"topic": "simple pendulum"})
            self.assertEqual(res.status_code, 422)
            body = res.json()
            self.assertIn("error", body)
            self.assertIn("3 attempts", body["error"])
            self.assertEqual(len(fake.calls), 4)  # 1 research + 3 stage2 repairs
            self.assertEqual(len(body["attempt_logs"]), 4)
        finally:
            app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()

