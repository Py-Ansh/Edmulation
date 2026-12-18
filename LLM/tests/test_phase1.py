"""Phase 1 unit tests for schemas, Stage 1 retry logic, and FastAPI routes."""

import json
import unittest

from fastapi.testclient import TestClient

from LLM.main import app, get_llm_client
from LLM.research.stage1 import Stage1ValidationError, run_stage1


def _valid_brief_dict() -> dict:
    return {
        "topic": "Simple Pendulum",
        "summary": "A mass on a string swings back and forth under gravity.",
        "core_theory": "Gravity pulls the bob toward the lowest point, creating a restoring torque.",
        "equations": [
            {
                "name": "Equation of Motion",
                "latex": r"\frac{d^2\theta}{dt^2} = -\frac{g}{L}\sin(\theta)",
                "symbols": [
                    {"symbol": r"\theta", "meaning": "angle from vertical", "si_unit": "rad"},
                    {"symbol": "g", "meaning": "gravitational acceleration", "si_unit": "m/s^2"},
                    {"symbol": "L", "meaning": "pendulum length", "si_unit": "m"},
                ],
            }
        ],
        "parameters": [
            {
                "name": "Length",
                "symbol": "L",
                "default": 1.0,
                "min": 0.2,
                "max": 3.0,
                "step": 0.1,
                "unit": "m",
            },
            {
                "name": "Gravity",
                "symbol": "g",
                "default": 9.81,
                "min": 1.0,
                "max": 20.0,
                "step": 0.1,
                "unit": "m/s^2",
            },
        ],
        "derived_quantities": [
            {
                "name": "Total Mechanical Energy",
                "symbol": "E",
                "unit": "J",
                "formula_description": "0.5 * m * (L * omega)^2 + m * g * L * (1 - cos(theta))",
            }
        ],
        "assumptions": ["Massless inextensible string", "Point mass bob", "No air drag"],
        "limits_of_validity": ["Small-angle formula T=2*pi*sqrt(L/g) breaks down at large angles"],
        "common_misconceptions": ["Heavier bobs swing faster (mass cancels out in gravity)"],
        "numerical_method": {
            "method": "RK4",
            "dt": 0.016,
            "stability_notes": "RK4 keeps energy drift negligible at dt=0.016 s.",
        },
        "visualization": {
            "main_animation": "Swinging bob on a rod with velocity vector and pivot.",
            "graphs": [
                {
                    "title": "Angle vs Time",
                    "x_label": "Time (s)",
                    "y_label": "Angle (rad)",
                    "description": "Live theta(t) curve.",
                }
            ],
            "parameter_range_notes": "Length 0.2-3.0 m covers fast to slow swings cleanly.",
        },
        "recommended_libraries": ["chartjs", "katex", "unknown_lib"],
        "detailed_prompt": (
            "# Build a Complete Simple Pendulum Simulator — Single HTML File\n\n"
            "## 1. Architecture & Platform Constraints\n"
            "- Standalone HTML5, pure CSS3, Vanilla JS with preloaded THREE r187, Chart 4.6.3, KaTeX 0.19.1.\n\n"
            "## 2. UI Layout & Dark-Glass Design System\n"
            "- Near-black #050507 background, frosted glass cards rgba(255,255,255,0.045), #F3F3F3 white buttons.\n"
            "- Left 320px sidebar, right non-collapsible 540px viewport container (flex-shrink: 0; min-height: 480px).\n\n"
            "## 3. 3D Scene Environment, Lighting & Camera Framing\n"
            "- Studio lab profile (#0b1018), RoomEnvironment IBL, brushed bench at Y=0, +Y up, 1 unit = 1 m.\n"
            "- Camera presets Default, Side, Front, Top, Follow with OrbitControls and Reset Camera button.\n\n"
            "## 4. 3D Apparatus CAD Assembly Table & Materials\n"
            "| Component | Parent | Primitives | Exact Position | Material |\n"
            "| Base | rig | BoxGeometry(0.6,0.06,0.4) | y=0.03 | brushed dark metal |\n"
            "| Rod & Bob | pivot | CylinderGeometry + SphereGeometry(0.12) | y=L below pivot | brass metalness 0.85 |\n"
            "- Procedural CanvasTexture scale and Sprite floating labels, ArrowHelper velocity & gravity vectors.\n\n"
            "## 5. Exact Physics / Chemistry / Math Engine & State Schema\n"
            "- PARAMS: { length: 1.0, gravity: 9.81, theta0: 0.6, damping: 0.02 }.\n"
            "- STATE: { t: 0, theta: 0.6, omega: 0, running: true }; fixed-dt RK4 accumulator dt = 0.008 s.\n\n"
            "## 6. Parameters, Controls & 8+ Domain Presets Table\n"
            "- At least 8 distinct presets (Small Angle, Large Nonlinear Swing, Heavy Damping, Moon Gravity, etc.).\n"
            "- Controls: Launch/Pause, Reset, Replay, Step, Speed 0.25x..4x, View Toggle, Snapshot, CSV Export.\n\n"
            "## 7. Isolated Synced 2D Scientific Canvas Blueprint\n"
            "- Dark #080a0f 2D canvas synced 1:1 with STATE, engineering grid, gradient bob, vector arrows.\n\n"
            "## 8. Live Telemetry HUD, Summary Cards & Comparison Mode\n"
            "- HUD readouts for time, angle (rad), angular speed, total energy; 4 summary cards; comparison table.\n\n"
            "## 9. 4 Real-Time Linear-Axis Chart.js Graphs\n"
            "- 4 scatter+line charts with scales.x.type = 'linear': theta(t), omega(t), phase portrait, energy vs time.\n\n"
            "## 10. KaTeX Governing Equations & Zero-Dollar-Sign Rule\n"
            "- Render equations via katex.render(String.raw`...`) on DOMContentLoaded; zero $ in UI labels.\n\n"
            "## 11. Verification & Edge-Case Checklist\n"
            "- Energy conservation sanity check, zero NaN values, smooth resize, valid CSV."
        ),
    }


class FakeLLMClient:
    """Deterministic test double returning queued responses."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    def generate(self, system: str, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        self.calls.append({"system": system, "messages": list(messages), "temperature": temperature})
        return self._responses.pop(0)


class Phase1Tests(unittest.TestCase):
    def test_stage1_retries_once_on_validation_error(self) -> None:
        bad_payload = _valid_brief_dict()
        bad_payload["equations"] = []  # Missing equations must trigger validation failure + retry.
        good_payload = _valid_brief_dict()

        fake = FakeLLMClient(
            [
                json.dumps(bad_payload),
                f"```json\n{json.dumps(good_payload)}\n```",
            ]
        )

        result = run_stage1("simple pendulum", client=fake)
        self.assertEqual(result.attempts, 2)
        self.assertFalse(result.web_search_used)
        self.assertEqual(result.brief.recommended_libraries, ["chartjs", "katex", "threejs"])
        self.assertEqual(fake.calls[0]["temperature"], 0.3)
        self.assertIn("equations", fake.calls[1]["messages"][-1]["content"])

    def test_stage1_fails_cleanly_after_two_invalid_attempts(self) -> None:
        fake = FakeLLMClient(["not json at all", "{still broken"])
        with self.assertRaises(Stage1ValidationError):
            run_stage1("simple pendulum", client=fake)

    def test_health_and_research_endpoints(self) -> None:
        fake = FakeLLMClient([json.dumps(_valid_brief_dict())])
        app.dependency_overrides[get_llm_client] = lambda: fake
        try:
            client = TestClient(app)
            health_res = client.get("/health")
            self.assertEqual(health_res.status_code, 200)
            self.assertEqual(health_res.json()["status"], "ok")

            res = client.post("/research", json={"topic": "simple pendulum"})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["attempts"], 1)
            self.assertEqual(data["brief"]["topic"], "Simple Pendulum")
            self.assertEqual(len(data["brief"]["equations"]), 1)
            self.assertEqual(len(data["brief"]["parameters"]), 2)
        finally:
            app.dependency_overrides.clear()

    def test_stage1_parses_delimited_brief_and_detailed_prompt_with_retry(self) -> None:
        brief_only = _valid_brief_dict()
        brief_only["detailed_prompt"] = ""
        full_delimited = (
            "===BRIEF_JSON===\n"
            f"{json.dumps({k: v for k, v in _valid_brief_dict().items() if k != 'detailed_prompt'})}\n"
            "===DETAILED_PROMPT===\n"
            "```markdown\n"
            f"{_valid_brief_dict()['detailed_prompt']}\n"
            "```"
        )
        fake = FakeLLMClient([json.dumps(brief_only), full_delimited])
        res = run_stage1("simple pendulum", client=fake)
        self.assertEqual(res.attempts, 2)
        self.assertIn("# Build a Complete Simple Pendulum Simulator", res.brief.detailed_prompt)
        self.assertIn("detailed_prompt", fake.calls[1]["messages"][-1]["content"])


if __name__ == "__main__":
    unittest.main()
