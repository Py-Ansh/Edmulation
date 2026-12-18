"""Phase 3 tests: real Playwright browser validation + 3-attempt auto-repair loop."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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
      const sim = document.getElementById('sim');
      const ctx = sim.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, sim.width, sim.height);
      ctx.fillStyle = '#2563eb';
      ctx.fillRect(40, 40, 80, 80);
      if (window.Chart) {
        new Chart(document.getElementById('chart'), {
          type: 'scatter',
          data: { datasets: [{ label: 'y', data: [{x: 0, y: 1}, {x: 1, y: 2}], showLine: true }] },
          options: { animation: false, responsive: false, scales: { x: { type: 'linear' } } }
        });
      }
    });
  </script>
</body>
</html>"""
    html, _ = inject_security_and_libraries(body, ["chartjs", "katex"])
    return html


class Phase3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._env_patcher = patch.dict(
            os.environ,
            {"PLAYWRIGHT_ERROR_DB_PATH": str(Path(cls._tmpdir.name) / "test_errors.db")},
        )
        cls._env_patcher.start()
        cls.validator = PlaywrightValidator(wait_ms=400)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._env_patcher.stop()
        cls._tmpdir.cleanup()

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

    def test_playwright_catches_collapsed_zero_height_canvas(self) -> None:
        flex_collapsed = """<!DOCTYPE html><html><head><style>
          .col { display: flex; flex-direction: column; height: 200px; }
          .viewport { width: 100%; height: 0; overflow: hidden; }
          .spacer { flex: 0 0 220px; }
        </style></head><body>
          <div class="col">
            <div class="viewport"><canvas id="main3d"></canvas></div>
            <div class="spacer"><canvas id="chart1" width="300" height="180"></canvas></div>
          </div>
          <script>
            const c = document.getElementById('chart1').getContext('2d');
            c.fillStyle = '#38bdf8'; c.fillRect(10, 10, 120, 120);
          </script>
        </body></html>"""
        html, _ = inject_security_and_libraries(flex_collapsed, [])
        res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        self.assertIn("collapsed", "\n".join(res.errors).lower())

    def test_static_js_syntax_error_returns_exact_line_excerpt(self) -> None:
        syntax_broken = """<!DOCTYPE html><html><head></head><body>
          <canvas id="sim" width="300" height="200"></canvas>
          <script>
            const a = 1;
            const bad = { x: ;
            const b = 2;
          </script>
        </body></html>"""
        html, _ = inject_security_and_libraries(syntax_broken, [])
        res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        joined = "\n".join(res.errors)
        self.assertIn("SyntaxError", joined)
        self.assertIn(">>>", joined)

    def test_playwright_catches_csp_blocked_fetch(self) -> None:
        net_body = """<!DOCTYPE html><html><head></head><body>
          <canvas id="sim" width="300" height="200"></canvas>
          <script>
            const ctx = document.getElementById('sim').getContext('2d');
            ctx.fillStyle = '#111'; ctx.fillRect(10, 10, 50, 50);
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
            const ctx = document.getElementById('sim').getContext('2d');
            ctx.fillStyle = '#38bdf8'; ctx.fillRect(20, 20, 60, 60);
            document.getElementById('sl').addEventListener('input', () => {
              document.getElementById('out').textContent = 'NaN m';
            });
          </script>
        </body></html>"""
        html, _ = inject_security_and_libraries(nan_body, [])
        res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        self.assertTrue(any("NaN" in err for err in res.errors))

    def test_playwright_timeout_returns_validation_error_without_crashing(self) -> None:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        class FakePage:
            def set_default_timeout(self, ms): pass
            def on(self, ev, fn): pass
            def set_content(self, html, wait_until="load", timeout=40000):
                self.seen_timeout = timeout
                raise PlaywrightTimeoutError("Timeout 40000ms exceeded.")

        fake_page = FakePage()
        fake_browser = type("FakeBrowser", (), {"new_page": lambda self, **kw: fake_page, "close": lambda self: None})()
        fake_pw = type("FakePW", (), {"chromium": type("C", (), {"launch": lambda self, **kw: fake_browser})()})()
        fake_cm = type("CM", (), {"__enter__": lambda self: fake_pw, "__exit__": lambda self, *a: False})()

        html, _ = inject_security_and_libraries("<!DOCTYPE html><html><body><canvas id='s' width='300' height='200'></canvas></body></html>", [])
        with patch("playwright.sync_api.sync_playwright", return_value=fake_cm):
            res = self.validator.validate(html, [])
        self.assertFalse(res.ok)
        self.assertEqual(fake_page.seen_timeout, 40000)
        self.assertIn("timed out after 40s", res.errors[0])

    def test_repair_loop_recovers_on_second_attempt_reusing_brief(self) -> None:
        brief = KnowledgeBrief.model_validate(_valid_brief_dict())
        broken_html = "<!DOCTYPE html><html><body><canvas id='c' width='300' height='200'></canvas><script>oops();</script></body></html>"
        fixed_html = _good_html()

        fake = FakeLLMClient([broken_html, fixed_html])
        res = run_stage2(brief=brief, client=fake, validator=self.validator, max_attempts=3)
        self.assertEqual(res.attempts, 2)
        self.assertEqual(len(fake.calls), 2)
        # Verify fresh 3-turn repair context and Playwright error feedback.
        self.assertEqual(len(fake.calls[1]["messages"]), 3)
        repair_prompt = fake.calls[1]["messages"][-1]["content"]
        self.assertIn("pageerror", repair_prompt)

    def test_generate_returns_clean_error_json_after_3_failed_attempts(self) -> None:
        brief_json = json.dumps(_valid_brief_dict())
        bad_html = "<!DOCTYPE html><html><body><div>$$unrendered$$</div></body></html>"
        # 1 Stage 1 call + 3 Stage 2 calls (brief reused, Stage 1 NOT retried).
        fake = FakeLLMClient([brief_json, bad_html, bad_html, bad_html])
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
            # Confirm 3rd attempt stayed a 3-turn repair list (no stacked history bloat).
            self.assertEqual(len(fake.calls[3]["messages"]), 3)
        finally:
            app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()

