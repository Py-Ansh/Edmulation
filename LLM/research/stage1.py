"""Stage 1: Research a topic and generate a KnowledgeBrief + complete Stage 2 build prompt."""

from dataclasses import dataclass
import json
import logging
import re
from typing import Any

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

STAGE1_SYSTEM_PROMPT = r"""You are a principal scientific simulation architect, 3D technical artist, and computational physicist.
Given ANY physics, chemistry, or mathematics topic, produce TWO sections separated by exact markers:

===BRIEF_JSON===
{
  "topic": "string",
  "summary": "accurate, student-level summary (2-4 sentences)",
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
  "assumptions": ["idealization 1"],
  "limits_of_validity": ["where the model breaks down"],
  "common_misconceptions": ["misconception + correction"],
  "numerical_method": {
    "method": "RK4 (or Velocity Verlet, Fixed-dt Bisection, etc.)",
    "dt": 0.008,
    "stability_notes": "fixed-dt accumulator stability justification"
  },
  "visualization": {
    "main_animation": "3D and synced 2D scientific scene summary",
    "graphs": [
      {"title": "Graph 1", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 2", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 3", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."},
      {"title": "Graph 4", "x_label": "X (unit)", "y_label": "Y (unit)", "description": "..."}
    ],
    "parameter_range_notes": "why chosen ranges cover all physical regimes"
  },
  "recommended_libraries": ["threejs", "chartjs", "katex"]
}

===DETAILED_PROMPT===
# Build a Studio-Grade <Topic> Simulator — Single HTML File
(Write an exhaustive, engineering-grade blueprint for the Stage 2 code-generation model. Do NOT write HTML/CSS/JS code here; write exact coordinates, formulas, tables, and visual specs so Stage 2 never has to guess!)

RULES FOR `===BRIEF_JSON===`:
- Every `unit` and `si_unit` MUST be non-empty (write `"dimensionless"` for unitless quantities, NEVER `""`).
- `recommended_libraries`: choose ONLY from `chartjs`, `matterjs`, `katex`, `threejs`, `mathjs`, `p5js`, `d3`, `plotly`. Always include `"threejs"`, `"chartjs"`, and `"katex"` for 3D+2D physical/chemical/geometric simulations.
- Every parameter `symbol` in `===BRIEF_JSON===` must correspond 1:1 with the camelCase JS parameter key in `===DETAILED_PROMPT===`.

REQUIRED STRUCTURE FOR `===DETAILED_PROMPT===` (Include ALL 11 exact `##` headings below—be hyper-specific and numeric):

## 1. Architecture & Platform Constraints
- Single standalone HTML5 + pure CSS3 + Vanilla JS file using preloaded globals (`THREE` r187 with `THREE.OrbitControls` & `THREE.RoomEnvironment`, `Chart` 4.6.3, `katex` 0.19.1 with `mhchem`).
- No `<script src>`, no `<link href>`, no Tailwind/FontAwesome CDN, no `fetch`/network calls, no `FontLoader` (use `CanvasTexture` on `THREE.Sprite`).

## 2. UI Layout & Dark-Glass Design System
- Fixed near-black `#050507` canvas shell, frosted dark panels (`rgba(255,255,255,0.045)`, `1px solid rgba(255,255,255,0.09)`), `#F3F3F3` primary text, `#929292` muted text, white `#F3F3F3` primary buttons with `#050507` text, tabular numerals (`font-variant-numeric: tabular-nums`).
- Compact top header (`min-height: 56px`, `flex-wrap: wrap`), left 320px parameter/preset sidebar, right main stage with a non-collapsible `540px` viewport container (`flex: 0 0 auto; min-height: 480px`), floating top-left Telemetry HUD, 4 summary metric cards, Comparison Mode table, 2x2 Chart.js grid (`height: 240px` wrappers), and KaTeX Governing Equations panel.

## 3. 3D Scene Environment, Lighting & Camera Framing
- Choose ONE matching aesthetic profile for `<Topic>`:
  - `studio_lab` (mechanics bench, optics rail, chemistry glassware, circuits, thermodynamics): clean dark-slate studio background `#0b1018`, `RoomEnvironment` IBL via `PMREMGenerator`, brushed slate lab bench at `Y = 0` with procedural millimeter/grid `CanvasTexture`, subtle studio fog.
  - `outdoor_field` (projectiles, wind/drag, waves, meteorology): procedural sky dome (`#1e3a5f` -> `#6bb6e8` -> `#dceeff`), `RoomEnvironment` IBL, textured ground plane at `Y = 0` with distance markers/ticks, subtle horizon haze.
  - `deep_space` (orbits, astrophysics, EM fields, quantum orbitals): `#04060c` void, starfield `THREE.Points`, soft additive glow sprites.
- Specify exact **Scene Coordinate Datum**: `+Y` up, `Y = 0` bench/ground surface, `1 world unit = <exact meters/cm>`, and total scene bounding box `X in [min, max], Y in [min, max], Z in [min, max]`.
- Specify exact **3-Point Lighting**: `HemisphereLight` colors/intensity, shadow-casting key `DirectionalLight` position `(x, y, z)` and tight orthographic shadow frustum matching the bounding box, and rim `DirectionalLight` position/color.
- Specify an exact **Camera Presets Table** (`Default`, `Side`, `Front`, `Top`, `Follow`) with numeric `camera.position (x, y, z)` and `controls.target (x, y, z)`, plus `minDistance`, `maxDistance`, `maxPolarAngle`, Auto-Follow toggle, and separate `Reset Camera` button.

## 4. 3D Apparatus CAD Assembly Table & Materials (ZERO Floating/Clipping Parts)
- Provide a concrete **Markdown table** of EVERY static and moving sub-component in the 3D scene:
  `| Component | Parent Group | Three.js r187 Primitives & Dimensions | Exact Position / Contact Formula | Material (color, roughness, metalness, transmission/texture) |`
- Every resting part MUST touch its support via exact arithmetic (e.g., `base.y = baseH/2`, `rod.y = baseH + rodH/2`, `joint.y = baseH + rodH`).
- Ban single-box placeholders: compose recognizable lab apparatus using `CylinderGeometry`, `CapsuleGeometry`, `LatheGeometry` (flasks/lenses/nozzles), `TorusGeometry` (clamps/rings/coils), `TubeGeometry` (wires/tubes/springs), `BoxGeometry` with trim collars, and `SphereGeometry` (>= 24 segments).
- Specify at least **2 procedural `CanvasTexture`s** (e.g., graduated ruler/burette scale, brushed anodized aluminum, optical breadboard hole grid, slate bench grain, gauge dial).
- Specify **Single-Source-of-Truth Anchors**: exact world anchor coordinates shared between 3D mesh transforms and the physics engine, plus dynamic `THREE.ArrowHelper` vectors (with color legend and individual toggles) and `CanvasTexture` `THREE.Sprite` floating readouts.

## 5. Exact Physics / Chemistry / Math Engine & State Schema
- Specify exact camelCase JS keys for:
  - `PARAMS`: `{ key: defaultVal, ... }` (exact 1:1 match with sliders and presets)
  - `STATE`: `{ t, ..., running, paused, finished }`
  - `HISTORY_POINT`: `{ t, ... }` (exact numeric fields pushed to shared history)
- Write every governing ODE / algebraic / thermodynamic / equilibrium equation explicitly, including toggleable non-ideal effects.
- Specify the exact numerical integrator (`RK4` / `Velocity Verlet` / `Bisection` / `Analytic`), fixed `dt`, accumulator clamping (`dtFrame = Math.min(rawDt, 0.05)`), boundary/stop/bounce conditions, and edge-case clamps.

## 6. Parameters, Controls & 8+ Domain Presets Table
- Complete parameter table: `| JS Key | Label (Unicode only, NO $) | Min | Max | Step | Default | Unit |`
- Complete **Presets Markdown Table** (at least 8 physically distinct, named presets) listing exact numeric values for EVERY JS key in `PARAMS`.
- Controls checklist: `Start / Launch`, `Pause / Resume`, `Reset` (physics only), `Replay`, `Step (+dt)`, Speed (`0.25x`, `0.5x`, `1x`, `2x`, `4x`), `3D / 2D View` toggle, `Save Settings`, `Restore Defaults`, `Snapshot (PNG)`, `Export CSV`, `Fullscreen`.

## 7. Isolated Synced 2D Scientific Canvas Blueprint
- Pure `#080a0f` dark lab canvas, zero 3D scenery:
  - Exact world bounds `[xMin, xMax]` and `[yMin, yMax]` + `worldToScreen(wx, wy)` aspect-preserving fit formula with padding.
  - Exact back-to-front draw order: (1) subtle minor/major engineering grid + labeled axes + scale bar, (2) crisp 2D cross-section of the apparatus using linear/radial gradients, (3) continuous trail with alpha fade and key markers, (4) shaded moving object(s), (5) scaled vector arrows with filled arrowheads and dark-pill labels, (6) live dimension lines/callouts.
  - Explicit 1:1 shared-state rule: reads the exact same `STATE` and `HISTORY` arrays as 3D; switching views NEVER resets physics.

## 8. Live Telemetry HUD, Summary Cards & Comparison Mode
- Exact list of 6-8 HUD readouts (label, `STATE`/derived expression, decimals, unit).
- Exact 4 summary result cards (metric, formula, unit).
- Comparison Mode table columns + "Record Run" / "Clear Runs" behavior.

## 9. 4 Real-Time Linear-Axis Chart.js Graphs
- Exact specification table for all 4 graphs:
  `| # | Title (no $) | X Axis (key, label, unit) | Y Series (keys, labels, hex colors, units) | Notes (signed values, reference lines) |`
- All 4 charts MUST use `type: 'scatter'` with `showLine: true`, `scales.x.type = 'linear'`, `{x, y}` numeric pairs from ONE shared `HISTORY` array (max 800 points), `animation: false`, `maintainAspectRatio: false`.

## 10. KaTeX Governing Equations & Zero-Dollar-Sign Rule
- Exact list of 3-6 display equations (title + clean LaTeX string without `$` delimiters; chemistry may use `\ce{...}`) to be rendered via `katex.render(String.raw\`...\`, el, { displayMode: true, throwOnError: false })`.
- ZERO `$` or `$$` in any label, slider, HUD, chart title/axis/tooltip, table, or preset. Use Unicode (`θ`, `ω`, `λ`, `ζ`, `μ`, `Δ`, `°`, `²`).

## 11. Verification & Edge-Case Checklist
- Topic-specific numerical sanity checks (conservation law, limiting case, equilibrium) plus runtime checks (no `NaN`, clean 3D<->2D toggle, smooth resize, valid CSV).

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


def _format_user_prompt(
    topic: str,
    snippets: list[SearchResult],
    has_image: bool = False,
) -> str:
    image_guidance = ""
    if has_image:
        image_guidance = (
            "\nUPLOADED REFERENCE IMAGE ATTACHED:\n"
            "- Carefully analyze the uploaded image (apparatus setup, physical/chemical/math phenomenon, "
            "labels, axes, equations, forces, circuits, or graphs shown).\n"
            "- Extract the exact concept and visual details from the image and incorporate them into both "
            "`===BRIEF_JSON===` and `===DETAILED_PROMPT===` so the simulation brings the image to life "
            "and explains it interactively.\n"
        )
    prompt = (
        f"Topic: {topic}\n"
        f"{image_guidance}\n"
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


_REQUIRED_BLUEPRINT_HEADINGS = ("## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 9.")


def _validate_detailed_prompt(prompt_text: str) -> None:
    stripped = prompt_text.strip()
    if len(stripped) < 1500:
        raise ValueError(
            f"`detailed_prompt` (under ===DETAILED_PROMPT===) is missing or too short ({len(stripped)} chars; "
            "must be >= 1500 chars covering CAD coordinates, materials, JS schema, 8+ presets, 2D view, and 4 graphs)."
        )
    missing = [h for h in _REQUIRED_BLUEPRINT_HEADINGS if h not in stripped]
    if missing:
        raise ValueError(
            f"`detailed_prompt` is missing required blueprint section(s): {', '.join(missing)}. "
            "Include ALL 11 numbered `##` headings from ## 1. through ## 11.."
        )


def run_stage1(
    topic: str,
    client: TextGenerator,
    search_provider: SearchProvider | None = None,
    examples: list[dict] | None = None,  # kept optional for signature compatibility
    image: dict[str, str] | None = None,
) -> Stage1Result:
    """Run Stage 1 research + master prompt generation with schema validation and 1 retry."""
    settings = get_settings()
    provider = search_provider or get_search_provider()
    snippets = provider.search(topic) if settings.enable_web_search else []
    web_search_used = bool(snippets)

    user_msg: dict[str, Any] = {
        "role": "user",
        "content": _format_user_prompt(topic, snippets, has_image=bool(image)),
    }
    if image:
        user_msg["images"] = [image]

    messages: list[dict[str, Any]] = [user_msg]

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
            _validate_detailed_prompt(brief.detailed_prompt)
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
