"""Stage 1: Research a topic and generate a KnowledgeBrief + complete Stage 2 build prompt."""

from dataclasses import dataclass
import json
import logging
import re
from typing import Any

from pydantic import ValidationError

from ..client import TextGenerator
from ..config import get_settings
from ..schemas import KnowledgeBrief, RenderMode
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
    "tailwindcss",
]

_BRIEF_MARKER = "===BRIEF_JSON==="
_PROMPT_MARKER = "===DETAILED_PROMPT==="

_COMMON_PHYSICS_SECTION = r"""## 5. Exact Physics / Chemistry / Math Engine & State Schema
- Specify exact camelCase JS keys for:
  - `PARAMS`: `{ key: defaultVal, ... }` (exact 1:1 match with sliders and presets)
  - `STATE`: `{ t, ..., running, paused, finished }`
  - `HISTORY_POINT`: `{ t, ... }` (exact numeric fields pushed to shared history)
- Write every governing ODE / algebraic / thermodynamic / equilibrium equation explicitly, including toggleable non-ideal effects.
- Specify the exact numerical integrator (`RK4` / `Velocity Verlet` / `Bisection` / `Analytic`), fixed `dt`, accumulator clamping (`dtFrame = Math.min(rawDt, 0.05)`), boundary/stop/bounce conditions, and edge-case clamps."""

_THREE_SECTIONS_3_AND_4 = r"""## 3. 3D Scene Environment, Lighting & Camera Framing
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
- Specify **Single-Source-of-Truth Anchors**: exact world anchor coordinates shared between 3D mesh transforms and the physics engine, plus dynamic `THREE.ArrowHelper` vectors (with color legend and individual toggles) and `CanvasTexture` `THREE.Sprite` floating readouts."""


def build_stage1_system_prompt(render_mode: RenderMode = "both") -> str:
    """Build the Stage 1 system prompt tailored for '2d', 'both', or '3d' render_mode."""
    if render_mode == "2d":
        main_anim = "High-DPI 2D scientific canvas simulation summary"
        rec_libs_json = '["chartjs", "katex", "tailwindcss"]'
        rec_libs_rule = (
            "`recommended_libraries`: choose ONLY from `chartjs`, `matterjs`, `katex`, `mathjs`, `p5js`, `d3`, `plotly`, `tailwindcss`. "
            "**NEVER include `\"threejs\"` in 2D-only mode**; include `\"chartjs\"`, `\"katex\"`, and `\"tailwindcss\"` (plus `\"matterjs\"`/`\"d3\"`/`\"p5js\"` only if strictly needed, otherwise pure Canvas 2D)."
        )
        sec1 = (
            "## 1. Architecture & Platform Constraints\n"
            "- Single standalone HTML5 + Pure High-DPI 2D Canvas + Tailwind CSS v4 (preloaded Browser CDN) + custom CSS3 (only where needed, e.g. custom range thumb/glass) + Vanilla JS using preloaded globals (`Chart` 4.6.3, `katex` 0.19.1 with `mhchem`).\n"
            "- **NO Three.js, NO WebGL, NO OrbitControls.** No `<script src>`, no `<link href>`, no external Google Fonts `<link>`, no `fetch`/network calls."
        )
        header_desc = "Simulation title + compact status badge on the left; ONLY compact `PNG`, `CSV`, and `Fullscreen` ghost buttons on the right (**NO `3D | 2D` view toggle in header**, never dump transport or preset buttons in header)."
        dock_desc = "Primary `Start/Pause` CTA, `Step`, `Reset`, `Replay`, Speed segmented pills `0.25x–4x`, optional `Reset View` (if pan/zoom exists), and inline vector/layer legend (**NO 3D camera presets**)."
        tail_sections = (
            "## 7. Below-Viewport Telemetry Panel, Summary Cards & Comparison Mode\n"
            "- Exact list of 6-8 live telemetry readouts rendered in a sleek horizontal grid **BELOW `.viewport-stage`** (NEVER overlaid on top of the 2D canvas): label, `STATE`/derived expression, decimals, unit.\n"
            "- Exact 4 summary result cards (metric, formula, unit).\n"
            "- Comparison Mode table columns + \"Record Run\" / \"Clear Runs\" behavior.\n\n"
            "## 8. 4 Real-Time Linear-Axis Chart.js Graphs\n"
            "- Exact specification table for all 4 graphs:\n"
            "  `| # | Title (no $) | X Axis (key, label, unit) | Y Series (keys, labels, hex colors, units) | Notes (signed values, reference lines) |`\n"
            "- All 4 charts MUST use `type: 'scatter'` with `showLine: true`, `scales.x.type = 'linear'`, `{x, y}` numeric pairs from ONE shared `HISTORY` array (max 800 points), `animation: false`, `maintainAspectRatio: false`.\n\n"
            "## 9. KaTeX Governing Equations & Zero-Dollar-Sign Rule\n"
            "- Exact list of 3-6 display equations (title + clean LaTeX string without `$` delimiters; chemistry may use `\\ce{...}`) to be rendered via `katex.render(String.raw\\`...\\`, el, { displayMode: true, throwOnError: false })`.\n"
            "- ZERO `$` or `$$` in any label, slider, HUD, chart title/axis/tooltip, table, or preset. Use Unicode (`θ`, `ω`, `λ`, `ζ`, `μ`, `Δ`, `°`, `²`).\n\n"
            "## 10. Verification & Edge-Case Checklist\n"
            "- Topic-specific numerical sanity checks (conservation law, limiting case, equilibrium) plus runtime checks (no `NaN`, crisp HiDPI `devicePixelRatio` resize, zero-clipping world bounds across all slider extremes, smooth Canvas 2D frame pacing, valid CSV)."
        )
        middle_sections = (
            "## 3. 2D Scientific Canvas Scene, Coordinate Frame & Viewport Framing\n"
            "- Pure `#080a0f` dark scientific canvas, exact physical world bounds `[xMin, xMax]` and `[yMin, yMax]`, and aspect-preserving `worldToScreen(wx, wy)` coordinate mapping formula with responsive padding so apparatus never clips at any slider extreme.\n"
            "- Specify subtle minor/major engineering grid spacing, labeled numeric axes with SI units, physical scale bar, and optional direct canvas interaction (e.g., drag/click handle or live hover coordinate/value probe).\n\n"
            "## 4. 2D Apparatus Vector Geometry, Gradients & Visual Layers Table\n"
            "- Provide a concrete **Markdown table** of EVERY static and moving 2D visual element:\n"
            "  `| Element | Back-to-Front Layer | 2D Canvas Geometry & Exact World Coordinates | Styling (linear/radial gradients, stroke, lineWidth, crisp labels) |`\n"
            "- Include continuous alpha-faded trajectory trails, scaled vector arrows with filled arrowheads and dark-pill labels, and live dimension/annotation callouts.\n\n"
            f"{_COMMON_PHYSICS_SECTION}\n\n"
            "## 6. Parameters, Controls & 8+ Domain Presets Table\n"
            "- Complete parameter table: `| JS Key | Label (Unicode only, NO $) | Min | Max | Step | Default | Unit |`\n"
            "- Complete **Presets Markdown Table** (at least 8 physically distinct, named presets) listing exact numeric values for EVERY JS key in `PARAMS`.\n"
            "- Controls checklist: `Start / Launch`, `Pause / Resume`, `Reset` (physics only), `Replay`, `Step (+dt)`, Speed (`0.25x`, `0.5x`, `1x`, `2x`, `4x`), `Save Settings`, `Restore Defaults`, `Snapshot (PNG)`, `Export CSV`, `Fullscreen` (**NO `3D / 2D View` toggle**).\n\n"
            f"{tail_sections}"
        )
        prompt_headings_note = "Include ALL 10 exact `##` headings below—be hyper-specific and numeric"
    elif render_mode == "3d":
        main_anim = "3D Three.js interactive studio simulation summary"
        rec_libs_json = '["threejs", "chartjs", "katex", "tailwindcss"]'
        rec_libs_rule = '`recommended_libraries`: choose ONLY from `chartjs`, `matterjs`, `katex`, `threejs`, `mathjs`, `p5js`, `d3`, `plotly`, `tailwindcss`. Always include `"threejs"`, `"chartjs"`, `"katex"`, and `"tailwindcss"`.'
        sec1 = (
            "## 1. Architecture & Platform Constraints\n"
            "- Single standalone HTML5 + Three.js r187 (preloaded `THREE`, `THREE.OrbitControls` & `THREE.RoomEnvironment`) + Tailwind CSS v4 (preloaded Browser CDN) + custom CSS3 (only where needed, e.g. custom range thumb/glass) + Vanilla JS using preloaded globals (`Chart` 4.6.3, `katex` 0.19.1 with `mhchem`).\n"
            "- **3D-Only Mode — DO NOT build a 2D canvas or a `3D | 2D` view toggle.**\n"
            "- No `<script src>`, no `<link href>`, no external Google Fonts `<link>`, no `fetch`/network calls, no `FontLoader` (use `CanvasTexture` on `THREE.Sprite`)."
        )
        header_desc = "Simulation title + compact status badge on the left; ONLY compact `PNG`, `CSV`, and `Fullscreen` ghost buttons on the right (**NO `3D | 2D` view toggle in header**, never dump transport or preset buttons in header)."
        dock_desc = "Primary `Start/Pause` CTA, `Step`, `Reset`, `Replay`, Speed segmented pills `0.25x–4x`, Camera Presets segmented pills, `Auto-Follow`, `Reset Cam`, and inline vector legend."
        tail_sections = (
            "## 7. Below-Viewport Telemetry Panel, Summary Cards & Comparison Mode\n"
            "- Exact list of 6-8 live telemetry readouts rendered in a sleek horizontal grid **BELOW `.viewport-stage`** (NEVER overlaid on top of the 3D canvas): label, `STATE`/derived expression, decimals, unit.\n"
            "- Exact 4 summary result cards (metric, formula, unit).\n"
            "- Comparison Mode table columns + \"Record Run\" / \"Clear Runs\" behavior.\n\n"
            "## 8. 4 Real-Time Linear-Axis Chart.js Graphs\n"
            "- Exact specification table for all 4 graphs:\n"
            "  `| # | Title (no $) | X Axis (key, label, unit) | Y Series (keys, labels, hex colors, units) | Notes (signed values, reference lines) |`\n"
            "- All 4 charts MUST use `type: 'scatter'` with `showLine: true`, `scales.x.type = 'linear'`, `{x, y}` numeric pairs from ONE shared `HISTORY` array (max 800 points), `animation: false`, `maintainAspectRatio: false`.\n\n"
            "## 9. KaTeX Governing Equations & Zero-Dollar-Sign Rule\n"
            "- Exact list of 3-6 display equations (title + clean LaTeX string without `$` delimiters; chemistry may use `\\ce{...}`) to be rendered via `katex.render(String.raw\\`...\\`, el, { displayMode: true, throwOnError: false })`.\n"
            "- ZERO `$` or `$$` in any label, slider, HUD, chart title/axis/tooltip, table, or preset. Use Unicode (`θ`, `ω`, `λ`, `ζ`, `μ`, `Δ`, `°`, `²`).\n\n"
            "## 10. Verification & Edge-Case Checklist\n"
            "- Topic-specific numerical sanity checks (conservation law, limiting case, equilibrium) plus runtime checks (no `NaN`, smooth OrbitControls, camera presets, resize, valid CSV)."
        )
        middle_sections = (
            f"{_THREE_SECTIONS_3_AND_4}\n\n"
            f"{_COMMON_PHYSICS_SECTION}\n\n"
            "## 6. Parameters, Controls & 8+ Domain Presets Table\n"
            "- Complete parameter table: `| JS Key | Label (Unicode only, NO $) | Min | Max | Step | Default | Unit |`\n"
            "- Complete **Presets Markdown Table** (at least 8 physically distinct, named presets) listing exact numeric values for EVERY JS key in `PARAMS`.\n"
            "- Controls checklist: `Start / Launch`, `Pause / Resume`, `Reset` (physics only), `Replay`, `Step (+dt)`, Speed (`0.25x`, `0.5x`, `1x`, `2x`, `4x`), `Save Settings`, `Restore Defaults`, `Snapshot (PNG)`, `Export CSV`, `Fullscreen` (**NO `3D / 2D View` toggle**).\n\n"
            f"{tail_sections}"
        )
        prompt_headings_note = "Include ALL 10 exact `##` headings below—be hyper-specific and numeric"
    else:
        main_anim = "3D and synced 2D scientific scene summary"
        rec_libs_json = '["threejs", "chartjs", "katex", "tailwindcss"]'
        rec_libs_rule = '`recommended_libraries`: choose ONLY from `chartjs`, `matterjs`, `katex`, `threejs`, `mathjs`, `p5js`, `d3`, `plotly`, `tailwindcss`. Always include `"threejs"`, `"chartjs"`, `"katex"`, and `"tailwindcss"` for 3D+2D physical/chemical/geometric simulations.'
        sec1 = (
            "## 1. Architecture & Platform Constraints\n"
            "- Single standalone HTML5 + Tailwind CSS v4 (preloaded Browser CDN) + custom CSS3 (only where needed, e.g. custom range thumb/glass) + Vanilla JS file using preloaded globals (`THREE` r187 with `THREE.OrbitControls` & `THREE.RoomEnvironment`, `Chart` 4.6.3, `katex` 0.19.1 with `mhchem`).\n"
            "- No `<script src>`, no `<link href>`, no external Google Fonts `<link>`, no `fetch`/network calls, no `FontLoader` (use `CanvasTexture` on `THREE.Sprite`)."
        )
        header_desc = "Simulation title + compact status badge on the left; ONLY the `3D | 2D` segmented toggle + compact `PNG`, `CSV`, and `Fullscreen` ghost buttons on the right (never dump transport or preset buttons in the header)."
        dock_desc = "Primary `Start/Pause` CTA, `Step`, `Reset`, `Replay`, Speed segmented pills `0.25x–4x`, Camera Presets segmented pills, `Auto-Follow`, `Reset Cam`, and inline vector legend."
        tail_sections = (
            "## 7. Isolated Synced 2D Scientific Canvas Blueprint\n"
            "- Pure `#080a0f` dark lab canvas, zero 3D scenery:\n"
            "  - Exact world bounds `[xMin, xMax]` and `[yMin, yMax]` + `worldToScreen(wx, wy)` aspect-preserving fit formula with padding.\n"
            "  - Exact back-to-front draw order: (1) subtle minor/major engineering grid + labeled axes + scale bar, (2) crisp 2D cross-section of the apparatus using linear/radial gradients, (3) continuous trail with alpha fade and key markers, (4) shaded moving object(s), (5) scaled vector arrows with filled arrowheads and dark-pill labels, (6) live dimension lines/callouts.\n"
            "  - Explicit 1:1 shared-state rule: reads the exact same `STATE` and `HISTORY` arrays as 3D; switching views NEVER resets physics.\n\n"
            "## 8. Below-Viewport Telemetry Panel, Summary Cards & Comparison Mode\n"
            "- Exact list of 6-8 live telemetry readouts rendered in a sleek horizontal grid **BELOW `.viewport-stage`** (NEVER overlaid on top of the 3D/2D simulation canvas): label, `STATE`/derived expression, decimals, unit.\n"
            "- Exact 4 summary result cards (metric, formula, unit).\n"
            "- Comparison Mode table columns + \"Record Run\" / \"Clear Runs\" behavior.\n\n"
            "## 9. 4 Real-Time Linear-Axis Chart.js Graphs\n"
            "- Exact specification table for all 4 graphs:\n"
            "  `| # | Title (no $) | X Axis (key, label, unit) | Y Series (keys, labels, hex colors, units) | Notes (signed values, reference lines) |`\n"
            "- All 4 charts MUST use `type: 'scatter'` with `showLine: true`, `scales.x.type = 'linear'`, `{x, y}` numeric pairs from ONE shared `HISTORY` array (max 800 points), `animation: false`, `maintainAspectRatio: false`.\n\n"
            "## 10. KaTeX Governing Equations & Zero-Dollar-Sign Rule\n"
            "- Exact list of 3-6 display equations (title + clean LaTeX string without `$` delimiters; chemistry may use `\\ce{...}`) to be rendered via `katex.render(String.raw\\`...\\`, el, { displayMode: true, throwOnError: false })`.\n"
            "- ZERO `$` or `$$` in any label, slider, HUD, chart title/axis/tooltip, table, or preset. Use Unicode (`θ`, `ω`, `λ`, `ζ`, `μ`, `Δ`, `°`, `²`).\n\n"
            "## 11. Verification & Edge-Case Checklist\n"
            "- Topic-specific numerical sanity checks (conservation law, limiting case, equilibrium) plus runtime checks (no `NaN`, clean 3D<->2D toggle, smooth resize, valid CSV)."
        )
        middle_sections = (
            f"{_THREE_SECTIONS_3_AND_4}\n\n"
            f"{_COMMON_PHYSICS_SECTION}\n\n"
            "## 6. Parameters, Controls & 8+ Domain Presets Table\n"
            "- Complete parameter table: `| JS Key | Label (Unicode only, NO $) | Min | Max | Step | Default | Unit |`\n"
            "- Complete **Presets Markdown Table** (at least 8 physically distinct, named presets) listing exact numeric values for EVERY JS key in `PARAMS`.\n"
            "- Controls checklist: `Start / Launch`, `Pause / Resume`, `Reset` (physics only), `Replay`, `Step (+dt)`, Speed (`0.25x`, `0.5x`, `1x`, `2x`, `4x`), `3D / 2D View` toggle, `Save Settings`, `Restore Defaults`, `Snapshot (PNG)`, `Export CSV`, `Fullscreen`.\n\n"
            f"{tail_sections}"
        )
        prompt_headings_note = "Include ALL 11 exact `##` headings below—be hyper-specific and numeric"

    return f"""You are a principal scientific simulation architect, 3D technical artist, and computational physicist.
Given ANY physics, chemistry, or mathematics topic, produce TWO sections separated by exact markers:

===BRIEF_JSON===
{{
  "topic": "string",
  "summary": "accurate, student-level summary (2-4 sentences)",
  "core_theory": "concise explanation of underlying laws (4-6 sentences)",
  "equations": [
    {{
      "name": "Equation name",
      "latex": "LaTeX string (no surrounding $$)",
      "symbols": [
        {{"symbol": "x", "meaning": "physical meaning", "si_unit": "m"}}
      ]
    }}
  ],
  "parameters": [
    {{
      "name": "Parameter label",
      "symbol": "v0",
      "default": 25.0,
      "min": 0.0,
      "max": 200.0,
      "step": 1.0,
      "unit": "m/s"
    }}
  ],
  "derived_quantities": [
    {{
      "name": "Max Height",
      "symbol": "H_{{max}}",
      "unit": "m",
      "formula_description": "(v0 * sin(theta))^2 / (2 * g)"
    }}
  ],
  "assumptions": ["idealization 1"],
  "limits_of_validity": ["where the model breaks down"],
  "common_misconceptions": ["misconception + correction"],
  "numerical_method": {{
    "method": "RK4 (or Velocity Verlet, Fixed-dt Bisection, etc.)",
    "dt": 0.008,
    "stability_notes": "fixed-dt accumulator stability justification"
  }},
  "visualization": {{
    "main_animation": "{main_anim}",
    "graphs": [
      {{"title": "Graph 1", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."}},
      {{"title": "Graph 2", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."}},
      {{"title": "Graph 3", "x_label": "Time (s)", "y_label": "Value (unit)", "description": "..."}},
      {{"title": "Graph 4", "x_label": "X (unit)", "y_label": "Y (unit)", "description": "..."}}
    ],
    "parameter_range_notes": "why chosen ranges cover all physical regimes"
  }},
  "recommended_libraries": {rec_libs_json}
}}

===DETAILED_PROMPT===
# Build a Studio-Grade <Topic> Simulator — Single HTML File
(Write an exhaustive, engineering-grade blueprint for the Stage 2 code-generation model. Do NOT write HTML/CSS/JS code here; write exact coordinates, formulas, tables, and visual specs so Stage 2 never has to guess!)

RULES FOR `===BRIEF_JSON===`:
- Every `unit` and `si_unit` MUST be non-empty (write `"dimensionless"` for unitless quantities, NEVER `""`).
- {rec_libs_rule}
- Every parameter `symbol` in `===BRIEF_JSON===` must correspond 1:1 with the camelCase JS parameter key in `===DETAILED_PROMPT===`.

REQUIRED STRUCTURE FOR `===DETAILED_PROMPT===` ({prompt_headings_note}):

{sec1}

## 2. UI Layout, Typography & Tailwind Design System
- Dark scientific-instrument shell (`#050507` background, elevated `bg-zinc-900/70 border border-white/[0.08] rounded-xl` cards, nested `bg-zinc-950/70 border border-white/[0.06] rounded-lg` controls) using Tailwind CSS v4 utilities.
- Typography: `'Inter', system-ui, sans-serif` (`font-normal` 400 / `font-semibold` 600) for labels and headings; `'JetBrains Mono', ui-monospace, monospace` (`font-medium` 500, `tabular-nums`) for all live numbers, slider readouts, KPI cards, and table cells.
- **Unobstructed Viewport Rule (CRITICAL):** The main `.viewport-stage` (`clamp(320px, 58vh, 540px)`, `flex: 0 0 auto; min-height: 280px`) MUST remain **100% clear** — NEVER place floating telemetry boxes, parameter cards, or HUDs on top of the canvas.
- **Exact Workspace Architecture (Zero Cluttered Toolbars):**
  1. **Sticky Top Header (`h-14`):** {header_desc}
  2. **Left Parameter Sidebar (`lg:w-[300px]`, sticky & independently scrollable with slim dark scrollbar on desktop; collapses cleanly below `1024px`):** Grouped into (a) 2-column compact Preset Chips grid, (b) Custom `.sim-slider` Parameter Rows (label left, mono value badge right, filled progress slider below), (c) Pill Toggle Switches for non-ideal effects/vectors, and (d) `Save Settings` / `Restore Defaults` footer row.
  3. **Right Main Column (top-to-bottom):**
     - **Viewport Card:** Unobstructed `.viewport-stage` on top + attached **Unified Control & Camera Dock** directly underneath ({dock_desc}).
     - **Live Telemetry Strip:** Responsive 2–4 column grid of compact readout tiles directly below the Viewport Card.
     - **4 Summary Metric Cards**, **4 Linear-Axis Chart.js Graphs (2x2 on wide screens, `height: 240px` wrappers)**, **Comparison Mode Table** (`Record Run` / `Clear Runs`), and **KaTeX Governing Equations Grid** (each card horizontally scrollable with slim scrollbar).

{middle_sections}

Never write `<script src>` or HTML implementation code in Stage 1—produce ONLY the `===BRIEF_JSON===` and `===DETAILED_PROMPT===` blocks."""


STAGE1_SYSTEM_PROMPT = build_stage1_system_prompt("both")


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
    render_mode: RenderMode = "both",
) -> str:
    mode_labels = {
        "2d": "2D ONLY (High-DPI HTML5 2D Canvas — NO Three.js / WebGL)",
        "3d": "3D ONLY (Three.js r187 — NO 2D Canvas)",
        "both": "2D + 3D (Three.js r187 + synced 2D Canvas)",
    }
    mode_desc = mode_labels.get(render_mode, mode_labels["both"])
    view_note = (
        "2D High-DPI Canvas view only (no Three.js/WebGL)"
        if render_mode == "2d"
        else ("3D Three.js view only (no 2D canvas)" if render_mode == "3d" else "3D + 2D views where appropriate")
    )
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
        f"Render Mode: {mode_desc}\n"
        f"{image_guidance}\n"
        "Produce BOTH sections:\n"
        "1) `===BRIEF_JSON===` with valid KnowledgeBrief JSON (equations with symbol SI units, "
        "parameters with min < max and min <= default <= max, numerical method, 4 graph specs, "
        "and recommended_libraries).\n"
        "2) `===DETAILED_PROMPT===` containing the complete, exhaustive, topic-specific "
        "`# Build a Complete ... Simulator — Single HTML File` specification prompt (using the "
        f"#050507 Tailwind v4 dark-instrument theme with unobstructed viewport, unified control dock, custom sliders, and sticky sidebar, {view_note}, physics engine, parameters, "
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

_REQUIRED_HEADINGS_BY_MODE: dict[str, tuple[str, ...]] = {
    "both": ("## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 9."),
    "2d": ("## 3.", "## 4.", "## 5.", "## 6.", "## 8."),
    "3d": ("## 3.", "## 4.", "## 5.", "## 6.", "## 8."),
}


def _validate_detailed_prompt(prompt_text: str, render_mode: RenderMode = "both") -> None:
    stripped = prompt_text.strip()
    min_chars = 1200 if render_mode == "2d" else 1500
    if len(stripped) < min_chars:
        raise ValueError(
            f"`detailed_prompt` (under ===DETAILED_PROMPT===) is missing or too short ({len(stripped)} chars; "
            f"must be >= {min_chars} chars covering scene coordinates, apparatus specs, JS schema, 8+ presets, and 4 graphs)."
        )
    required_headings = _REQUIRED_HEADINGS_BY_MODE.get(render_mode, _REQUIRED_BLUEPRINT_HEADINGS)
    missing = [h for h in required_headings if h not in stripped]
    max_heading = 11 if render_mode == "both" else 10
    if missing:
        raise ValueError(
            f"`detailed_prompt` is missing required blueprint section(s): {', '.join(missing)}. "
            f"Include ALL {max_heading} numbered `##` headings from ## 1. through ## {max_heading}.."
        )


def run_stage1(
    topic: str,
    client: TextGenerator,
    search_provider: SearchProvider | None = None,
    examples: list[dict] | None = None,  # kept optional for signature compatibility
    image: dict[str, str] | None = None,
    render_mode: RenderMode = "both",
) -> Stage1Result:
    """Run Stage 1 research + master prompt generation with schema validation and 1 retry."""
    settings = get_settings()
    provider = search_provider or get_search_provider()
    snippets = provider.search(topic) if settings.enable_web_search else []
    web_search_used = bool(snippets)
    system_prompt = build_stage1_system_prompt(render_mode)

    user_msg: dict[str, Any] = {
        "role": "user",
        "content": _format_user_prompt(topic, snippets, has_image=bool(image), render_mode=render_mode),
    }
    if image:
        user_msg["images"] = [image]

    messages: list[dict[str, Any]] = [user_msg]

    last_error = ""
    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        raw_output = client.generate(
            system=system_prompt,
            messages=messages,
            temperature=settings.research_temperature,
        )
        try:
            payload = parse_stage1_output(raw_output)
            brief = KnowledgeBrief.model_validate(payload)
            _validate_detailed_prompt(brief.detailed_prompt, render_mode=render_mode)
            brief.render_mode = render_mode
            libs = [lib for lib in brief.recommended_libraries if lib in CATALOG_LIBRARY_NAMES]
            if render_mode == "2d":
                libs = [lib for lib in libs if lib != "threejs"]
            elif "threejs" not in libs:
                libs.append("threejs")
            brief.recommended_libraries = libs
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
