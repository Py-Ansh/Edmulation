"""Stage 1: Research a topic and generate a KnowledgeBrief + complete Stage 2 build prompt."""

from dataclasses import dataclass
import json
import logging
import re

from pydantic import ValidationError

from ..client import TextGenerator
from ..config import get_settings
from ..schemas import KnowledgeBrief
from .search import SearchProvider, SearchResult, get_search_provider

logger = logging.getLogger("llm.stage1")

CATALOG_LIBRARY_NAMES = [
    "chartjs",
    "matterjs",
    "katex",
    "threejs",
    "mathjs",
    "p5js",
    "d3",
    "plotly",
]

_BRIEF_MARKER = "===BRIEF_JSON==="
_PROMPT_MARKER = "===DETAILED_PROMPT==="

STAGE1_SYSTEM_PROMPT = """You are a master scientific simulation architect and prompt engineer.
Given ANY physics, chemistry, or mathematics topic, you produce TWO sections separated by exact markers:

===BRIEF_JSON===
{
  "topic": "string",
  "summary": "short, accurate, student-level summary (2-4 sentences)",
  "core_theory": "concise explanation of underlying laws (4-6 sentences)",
  "equations": [
    {
      "name": "Equation name",
      "latex": "LaTeX string (no surrounding $$)",
      "symbols": [
        {"symbol": "x", "meaning": "physical meaning", "si_unit": "m"}
      ]
    }
  ],
  "parameters": [
    {
      "name": "Parameter label",
      "symbol": "v0",
      "default": 25.0,
      "min": 0.0,
      "max": 200.0,
      "step": 1.0,
      "unit": "m/s"
    }
  ],
  "derived_quantities": [
    {
      "name": "Max Height",
      "symbol": "H_{max}",
      "unit": "m",
      "formula_description": "(v0 * sin(theta))^2 / (2 * g)"
    }
  ],
  "assumptions": ["idealization 1", "..."],
  "limits_of_validity": ["where the model breaks down", "..."],
  "common_misconceptions": ["misconception + correction", "..."],
  "numerical_method": {
    "method": "RK4 (or Velocity Verlet, Fixed-dt Bisection, etc.)",
    "dt": 0.016,
    "stability_notes": "fixed-dt accumulator stability justification"
  },
  "visualization": {
    "main_animation": "3D and/or 2D scientific scene description",
    "graphs": [
      {"title": "Graph 1", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 2", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 3", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 4", "x_label": "X (unit)", "y_label": "Y (unit)", "description": "..."}
    ],
    "parameter_range_notes": "why chosen ranges cover all regimes"
  },
  "recommended_libraries": ["threejs", "chartjs", "katex"]
}

===DETAILED_PROMPT===
# Build a Complete <Topic> Simulator — Single HTML File
(Write a comprehensive, self-contained specification prompt for the code-generation LLM—DO NOT write HTML/JS code here, write the full detailed prompt!)

RULES FOR `===BRIEF_JSON===`:
- Every `unit` and `si_unit` string MUST be non-empty (at least 1 character). For dimensionless quantities (e.g., refractive index `n`, Mach number, damping ratio), write `"dimensionless"`, NEVER `""`.

RULES FOR `recommended_libraries`:
- Choose ONLY from: `chartjs`, `matterjs`, `katex`, `threejs`, `mathjs`, `p5js`, `d3`, `plotly`.
- Always include `"chartjs"` (for 4 synchronized scientific graphs) and `"katex"` (for LaTeX equations).
- Include `"threejs"` (which includes `THREE.OrbitControls`) whenever a 3D physical environment fits the topic (most mechanics, optics, fields, astronomy, waves, molecules, fluid/gas vessels).
- Include `"matterjs"` ONLY as an optional 2D collision helper if appropriate (never let Matter.js override custom numerical physics).

RULES FOR `===DETAILED_PROMPT===` (MUST BE THOROUGH, SPECIFIC TO THIS TOPIC, AND SELF-CONTAINED):
Model `===DETAILED_PROMPT===` directly on an exhaustive engineering specification covering ALL of these sections customized specifically for `<Topic>`:
1. **Architecture & Single-File Rules:**
   - Pure HTML5, CSS3, Vanilla JavaScript, plus the chosen global libraries (`threejs` + `OrbitControls`, `chartjs`, `katex`, etc.) preloaded by the host pipeline.
   - Explicitly state: NO React/Next.js/TypeScript/npm, NO Tailwind CDN (use pure CSS3 custom classes), NO `<script src>` or `<link href>` tags, NO network requests (`fetch`, `XHR`, `WebSocket`), NO logos, website names, or branding.
2. **Website UI and Theme (FIXED EXACT DESIGN SYSTEM):**
   - Pure near-black background: `#050505` / `#050507`.
   - Dark grey translucent glass panels: `background: rgba(255, 255, 255, 0.045)`, `border: 1px solid rgba(255, 255, 255, 0.09)`, `backdrop-filter: blur(12px)`.
   - Primary text `#F3F3F3`, muted secondary text `#929292`, rounded corners (`0.75rem`), subtle shadows.
   - Primary buttons: simple white `#F3F3F3` with `#050505` dark text; secondary buttons: transparent dark grey `rgba(255, 255, 255, 0.08)` with subtle border. NO purple gradients, NO glowing neon buttons, NO AI landing-page fluff.
   - Responsive dashboard: clean top bar (`min-height: 56px`, `flex-wrap: wrap`, concise button labels), left controls + physics parameters sidebar, right simulation viewport (`flex-shrink: 0; min-height: 480px;` so CSS flexbox NEVER squishes it to 0px height) + live telemetry HUD overlay + 4 summary result cards, Comparison Mode table, 4-chart Chart.js grid, and Governing Equations section.
3. **Simulation Environment — 3D View (or Primary 3D/Lab Apparatus) + Camera System:**
   - If 3D applies: bright outdoor/laboratory 3D scene (`#D9F0FF` -> `#87CEEB` -> `#5CA9E6` sky or clean studio lab, `HemisphereLight`, `DirectionalLight` with shadows, `MeshStandardMaterial`, ground grid & measurement scale, surrounding context like mountains/trees/lab bench with visibility toggles).
   - `THREE.OrbitControls` (drag rotate, wheel zoom, right-drag pan, min/max distance, prevent going below ground), camera presets (`Default`, `Side`, `Front`, `Top`, `Follow`), Auto-Follow on Start/Launch vs Manual override, camera status badge, and separate `Reset Camera` button. Initialize `camera.position` and `controls.target` aimed directly at the apparatus center on load.
4. **Primary Apparatus, Moving Objects, Single-Source-of-Truth & Vectors:**
   - Describe the exact 3D/2D apparatus and moving objects (e.g. spheres, pistons, pendulums, flasks, waves, planets, charges—rendered with smooth `SphereGeometry` / radial gradients and accurate coaxial/height alignment on stands/benches, never floating disconnected blocks or tiny dots).
   - **Critical single-source-of-truth rule:** Derive physics initial positions/vectors directly from the apparatus geometry (e.g., muzzle/pivot/equilibrium coordinates) so visual orientation and numerical integration never mismatch.
   - Floating live label following the primary object + directional `THREE.ArrowHelper` (3D) / canvas arrows (2D) for key vector components + resultant, with individual toggles + Show All / Hide All.
5. **Physics / Chemistry / Mathematics Engine:**
   - List EVERY governing equation in exact math notation, plus non-ideal toggleable effects (air drag, damping, friction, wind, non-ideal gas, weak-acid dissociation, etc.).
   - Require a **fixed physics timestep (`dt`) with an accumulator-based loop** independent of rendering FPS, using RK4 / Velocity Verlet / exact bisection, proper ground/boundary collisions, and zero fake position updates.
6. **Simulation Settings, Parameters, Presets (`>= 8` domain presets), & Controls:**
   - Table/list of every parameter with exact `min..max`, `step`, `default`, SI unit, plus planet/environment/regime selector.
   - Functional controls: `Launch / Start`, `Pause / Resume`, `Reset` (separate from `Reset Camera`), `Replay`, `Step Forward (+1 fixed dt)`, playback speed (`0.25x`, `0.5x`, `1x`, `2x`, `4x`), `Save Settings` / `Restore Defaults`, `Fullscreen`, `Snapshot`, `CSV Export`.
7. **Continuous Trajectory / History Rendering & Isolated 2D View:**
   - Dynamic `BufferGeometry` / `Line` trajectory or state trail in 3D that NEVER flickers, resets mid-run, or z-fights, with start/peak/end markers and Show/Hide toggle.
   - Dedicated **2D View** mode: isolated dark scientific Canvas (`#08080a`) with ZERO 3D scenery, clean grid/axes, measurement scale, polished shaded projectile/object, vectors + live labels, auto-scaled without distortion, **synchronized 1:1** with the exact same physics state as 3D so switching views never restarts or alters physics.
8. **Live Telemetry HUD, Results Cards & Comparison Mode:**
   - Live HUD showing simulation time, positions, velocities, accelerations, and topic-specific metrics.
   - 4 post-run/summary cards + Comparison Mode recording runs into a comparison table.
9. **4 Real-Time Chart.js Graphs (Shared Synchronized History):**
   - Define 4 concrete `{x, y}` numerical linear-axis Chart.js scatter/line (`showLine: true`, `animation: false`) graphs derived from ONE shared simulation history array (never category indices or frame counts!), preserving signed negative values, dark grid styling, unit-formatted tooltips, init-once + update-in-place lifecycle, and full test conditions.
10. **Equations (KaTeX) & Global Dollar Sign (`$`) Display Bug Prevention:**
    - Render all governing equations cleanly with `katex.render(...)` on `DOMContentLoaded` (no raw LaTeX text, no visible `$` delimiters).
    - **CRITICAL GLOBAL RULE:** NEVER wrap symbols in `$...$` inside parameter names, HUD labels, summary cards, Comparison Mode headers, Graph titles/axes, Tooltips, or Presets! Write plain Unicode symbols (e.g., `Mass (m)`, `Damping Ratio (ζ)`, `Wavelength (λ)`, `25.0 m/s`, `45°`) and reserve LaTeX math strictly for the KaTeX equations section.
11. **Technical Architecture & Critical QA Checklist:**
    - Clean modular JS organization inside the single HTML file, single `requestAnimationFrame` loop, fixed-dt accumulator, `dispose()` cleanup, and full verification checklist (no console errors, no `NaN`, no disappearing trajectory, no broken controls).

Never write `<script src>` or HTML implementation code in Stage 1—produce ONLY the `===BRIEF_JSON===` and `===DETAILED_PROMPT===` blocks."""


class Stage1ValidationError(RuntimeError):
    """Raised when Stage 1 fails to produce a valid KnowledgeBrief + detailed_prompt after retry."""


@dataclass(frozen=True)
class Stage1Result:
    """Outcome of Stage 1 research."""

    brief: KnowledgeBrief
    attempts: int
    web_search_used: bool


def extract_json_object(raw_text: str) -> dict:
    """Extract and parse a JSON object from LLM output (tolerating code fences)."""
    cleaned = raw_text.strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object.")
    return parsed


def parse_stage1_output(raw_text: str) -> dict:
    """Parse either delimited (===BRIEF_JSON=== + ===DETAILED_PROMPT===) or pure JSON Stage 1 output."""
    if _BRIEF_MARKER in raw_text and _PROMPT_MARKER in raw_text:
        after_brief = raw_text.split(_BRIEF_MARKER, 1)[1]
        brief_part, prompt_part = after_brief.split(_PROMPT_MARKER, 1)
        payload = extract_json_object(brief_part)
        # Strip optional outer ```markdown fences around the detailed prompt.
        cleaned_prompt = prompt_part.strip()
        fence = re.match(r"^```(?:markdown|md|text)?\s*([\s\S]*?)\s*```$", cleaned_prompt, re.IGNORECASE)
        if fence:
            cleaned_prompt = fence.group(1).strip()
        payload["detailed_prompt"] = cleaned_prompt
        return payload

    return extract_json_object(raw_text)


def _format_user_prompt(topic: str, snippets: list[SearchResult]) -> str:
    prompt = (
        f"Topic: {topic}\n\n"
        "Produce BOTH sections:\n"
        "1) `===BRIEF_JSON===` with valid KnowledgeBrief JSON (equations with symbol SI units, "
        "parameters with min < max and min <= default <= max, numerical method, 4 graph specs, "
        "and recommended_libraries).\n"
        "2) `===DETAILED_PROMPT===` containing the complete, exhaustive, topic-specific "
        "`# Build a Complete ... Simulator — Single HTML File` specification prompt (using the "
        "#050505 dark-glass theme, 3D + 2D views where appropriate, physics engine, parameters, "
        "8+ presets, controls, telemetry, 4 synchronized Chart.js graphs, KaTeX equations, "
        "global no-`$` rule, and QA checklist)."
    )
    if snippets:
        formatted = "\n".join(
            f"- {item.title} ({item.url}): {item.snippet}" for item in snippets
        )
        prompt += f"\n\nOptional web context snippets:\n{formatted}"
    return prompt


def run_stage1(
    topic: str,
    client: TextGenerator,
    search_provider: SearchProvider | None = None,
    examples: list[dict] | None = None,  # kept optional for signature compatibility
) -> Stage1Result:
    """Run Stage 1 research + master prompt generation with schema validation and 1 retry."""
    settings = get_settings()
    provider = search_provider or get_search_provider()
    snippets = provider.search(topic) if settings.enable_web_search else []
    web_search_used = bool(snippets)

    messages: list[dict[str, str]] = [
        {"role": "user", "content": _format_user_prompt(topic, snippets)}
    ]

    last_error = ""
    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        raw_output = client.generate(
            system=STAGE1_SYSTEM_PROMPT,
            messages=messages,
            temperature=settings.research_temperature,
        )
        try:
            payload = parse_stage1_output(raw_output)
            brief = KnowledgeBrief.model_validate(payload)
            if len(brief.detailed_prompt.strip()) < 200:
                raise ValueError(
                    "`detailed_prompt` (under ===DETAILED_PROMPT===) is missing or too short "
                    "(must be a complete, multi-section specification prompt >= 200 chars)."
                )
            brief.recommended_libraries = [
                lib for lib in brief.recommended_libraries if lib in CATALOG_LIBRARY_NAMES
            ]
            return Stage1Result(brief=brief, attempts=attempt, web_search_used=web_search_used)
        except (json.JSONDecodeError, ValueError, ValidationError) as exc:
            last_error = str(exc)
            logger.warning("[Stage1] Attempt %d/%d validation failed: %s", attempt, max_attempts, last_error)
            if attempt < max_attempts:
                messages = [
                    messages[0],
                    {"role": "assistant", "content": raw_output},
                    {
                        "role": "user",
                        "content": (
                            "Your Stage 1 output failed validation with this error:\n"
                            f"{last_error}\n\n"
                            "Fix all issues (return BOTH `===BRIEF_JSON===` with valid JSON equations/parameters "
                            "and non-empty units such as 'dimensionless', and `===DETAILED_PROMPT===` with "
                            "the complete multi-section simulation prompt)."
                        ),
                    },
                ]

    raise Stage1ValidationError(
        f"Stage 1 failed schema validation after {max_attempts} attempts: {last_error}"
    )
