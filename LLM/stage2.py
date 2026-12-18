"""Stage 2: Build a self-contained, CSP-hardened raw HTML5 simulation from Stage 1's prompt."""

from dataclasses import dataclass
import logging
import re
from pathlib import Path
from typing import Any

from .client import TextGenerator
from .config import get_settings
from .error_memory import format_error_pitfalls_prompt, record_playwright_errors
from .libraries import (
    filter_known_libraries,
    inject_security_and_libraries,
    render_catalog_prompt,
    strip_injected_shell,
)
from .schemas import AttemptLog, KnowledgeBrief, RenderMode, Stage2Output
from .validator import HTMLValidator

logger = logging.getLogger("llm.stage2")

_HTML_FENCE_RE = re.compile(r"```(?:html)?\s*([\s\S]*?)\s*```", flags=re.IGNORECASE)
_DOCTYPE_RE = re.compile(r"<!DOCTYPE\s+html\b", flags=re.IGNORECASE)
_HTML_CLOSE_RE = re.compile(r"</html\s*>", flags=re.IGNORECASE)


def extract_raw_html(text: str) -> str:
    """Strip markdown fences and slice strictly from <!DOCTYPE html> to </html>."""
    cleaned = text.strip()
    fence_match = _HTML_FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    start_match = _DOCTYPE_RE.search(cleaned)
    if not start_match:
        raise ValueError("Stage 2 output missing <!DOCTYPE html> declaration.")

    end_matches = list(_HTML_CLOSE_RE.finditer(cleaned))
    if not end_matches:
        raise ValueError("Stage 2 output missing closing </html> tag.")

    sliced = cleaned[start_match.start() : end_matches[-1].end()].strip()
    if len(sliced) < 50:
        raise ValueError("Extracted HTML document is too short to be a valid simulation.")
    return sliced


def _resolve_stage2_libraries(
    brief: KnowledgeBrief,
    render_mode: RenderMode | None = None,
) -> list[str]:
    """Derive library names from the Stage 1 brief, blueprint, and target render_mode."""
    mode = render_mode or getattr(brief, "render_mode", "both") or "both"
    libs = list(brief.recommended_libraries or [])
    spec = brief.detailed_prompt or ""
    if brief.equations and "katex" not in libs:
        libs.append("katex")
    if brief.visualization.graphs and "chartjs" not in libs:
        libs.append("chartjs")
    if mode == "2d":
        libs = [lib for lib in libs if lib != "threejs"]
    elif (
        mode in ("3d", "both")
        and ("threejs" not in libs)
        and (mode == "3d" or "THREE." in spec or "OrbitControls" in spec or "threejs" in spec.lower() or not libs)
    ):
        libs.append("threejs")
    if "tailwindcss" not in libs:
        libs.append("tailwindcss")
    return libs


_STAGE2_SYSTEM_TEMPLATE = r"""You are a principal scientific simulation web engineer and 3D technical artist.
Implement the Stage 1 blueprint as ONE studio-grade, physically accurate, bug-free standalone HTML5 file.

=== 1. OUTPUT & SECURITY CONTRACT (NON-NEGOTIABLE) ===
- Output RAW HTML ONLY: start with `<!DOCTYPE html>` and end with `</html>`. No prose, no JSON wrapper, no markdown fences.
- **Tailwind CSS v4 Cascade & Runtime Safety (CRITICAL):**
  - Tailwind v4 Browser CDN (`@tailwindcss/browser@4`) + `Inter` (weights 400, 600) + `JetBrains Mono` (weight 500) are ALREADY preloaded by the server.
  - **NEVER write unlayered global resets or generic element rules in `<style>`** (no `* { margin: 0; padding: 0; }`, no `button { ... }`, no `table { ... }`, no `h1 { ... }`). In Tailwind v4, unlayered CSS overrides `@layer utilities` and destroys Tailwind spacing, colors, and button classes!
  - Put ONLY custom CSS inside `<style>` for: `.sim-slider` range track/thumb, dark slim scrollbars, `.viewport-stage` sizing, and `.chart-wrap` sizing.
  - **NEVER construct Tailwind classes dynamically** via string concatenation (e.g., `` `bg-${color}-500` ``). Always toggle complete, literal static class names via `classList` or lookup maps so the browser runtime compiles them.
  - Use inline `<svg>` (14–16px, `stroke="currentColor"`) or clean Unicode symbols for icons.
- NEVER write `<script src=...>` or `<link href=...>`. NEVER reference FontAwesome CDN, Google Fonts, or external images/HDRIs/fonts (Tailwind CDN + `Inter` + `JetBrains Mono` are already injected).
- NEVER call `fetch`, `XMLHttpRequest`, `WebSocket`, or `import(...)`.

=== 2. ZERO-CRASH JAVASCRIPT RULES (PREVENT ATTEMPT-1 ERRORS) ===
1. **Strict `fmt()` Rule (Zero `undefined.toFixed` Crashes):**
   Define these exact helpers at the top of `<script>` and NEVER call `.toFixed(` anywhere else in the file:
   ```js
   const fmt = (v, d = 2, fallback = '0.00') => {
     const n = Number(v);
     return Number.isFinite(n) ? n.toFixed(d) : fallback;
   };
   const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, Number.isFinite(v) ? v : lo));
   ```
2. **Strict `String.raw` Rule for KaTeX (Zero `SyntaxError: Invalid or unexpected token`):**
   ALWAYS pass LaTeX using `String.raw` template literals (e.g., `katex.render(String.raw`\frac{d^2\theta}{dt^2} + \frac{g}{L}\sin\theta = 0`, el, { displayMode: true, throwOnError: false })`). NEVER put raw LaTeX inside `'...'` or `"..."` strings.
3. **No Raw Line Breaks in Quoted Strings:** Always use `\n` explicitly in CSV generation (`rows.join('\n')`).
4. **Zero Raw `$` or `$$` in Visible UI Text:** Never write `$m$`, `$\theta$`, or `$$...$$` in labels, sliders, HUD, cards, tables, presets, or Chart.js titles/axes/tooltips. Use Unicode (`θ`, `ω`, `λ`, `ζ`, `μ`, `Δ`, `°`, `²`).
5. **Mandatory Top-to-Bottom Script Order (Follow Exactly):**
   Write `<script>` strictly in this order so every variable/key exists before it is referenced:
   (1) Safe helpers (`fmt`, `clamp`, `makeCanvasTexture`, `makeLabelSprite`)
   (2) `DEFAULT_PARAMS`, `PRESETS` (every preset specifies ALL keys in `DEFAULT_PARAMS`), `PARAMS`
   (3) Pure Physics/Chemistry/Math Kernel (`createInitialState`, `stepPhysics(dt)`, `computeDerived`) — ZERO DOM or THREE calls inside
   (4) 3D Three.js r187 Studio Module (`init3D`, `sync3D`, `setCameraPreset`, `resize3D`)
   (5) 2D Scientific Canvas Module (`init2D`, `render2D`, `resize2D`)
   (6) Chart.js 4.6.3 4-Graph Module (`initCharts`, `pushHistoryPoint`, `updateCharts`, `clearCharts`)
   (7) UI, HUD, Comparison Table, KaTeX, Presets, Save/Load, PNG Snapshot & CSV Export
   (8) `DOMContentLoaded` bootstrap, `ResizeObserver`, `setViewMode('3d'|'2d')`, and ONE `requestAnimationFrame` loop with fixed-`dt` accumulator (`acc += Math.min(rawDt, 0.05) * playbackSpeed`).

=== 3. THREE.JS r187 STUDIO REALISM CONTRACT ===
- `THREE`, `THREE.OrbitControls`, and `THREE.RoomEnvironment` are preloaded on `window` before `DOMContentLoaded` fires.
- **Mandatory Renderer & Studio IBL Setup:**
  - `renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });`
  - `renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));`
  - `renderer.outputColorSpace = THREE.SRGBColorSpace;`
  - `renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.1;`
  - `renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;`
  - Studio IBL reflections:
    `const pmrem = new THREE.PMREMGenerator(renderer);`
    `scene.environment = pmrem.fromScene(new THREE.RoomEnvironment(), 0.04).texture;`
    `pmrem.dispose();`
  - 3-point lighting: `HemisphereLight` + shadow-casting key `DirectionalLight` (2048x2048 shadow map, tight shadow frustum around apparatus, `shadow.bias = -0.0005`) + subtle cool rim `DirectionalLight`.
- **Believable Lab Apparatus & Coherent Assembly:**
  - Follow Stage 1's CAD Assembly Table coordinates exactly. Group sub-assemblies into `THREE.Group` hierarchies so parts move cohesively and NEVER float or clip.
  - Generate at least 2 procedural `CanvasTexture`s (e.g., graduated lab scale/ruler, slate bench grid, brushed aluminum grain, gauge face) with `texture.colorSpace = THREE.SRGBColorSpace`.
  - For glass/beakers/lenses in r187: use `MeshPhysicalMaterial({ color: 0xe0f2fe, roughness: 0.06, metalness: 0.0, transmission: 0.88, thickness: 0.35, ior: 1.5, clearcoat: 1.0, transparent: true, opacity: 1.0 })` plus thin rim rings (`TorusGeometry`) so glass refracts and reads crisply.
  - For 3D floating labels: render crisp high-DPI text onto a `CanvasTexture` and attach to a `THREE.Sprite` (NEVER `FontLoader`, which is blocked by CSP).
  - For 3D trajectories: pre-allocate a fixed-size `Float32Array(MAX_TRAIL * 3)` in `BufferGeometry`, update in place, and call `geom.setDrawRange(0, count)` + `posAttr.needsUpdate = true`.

=== 4. SYNCED 2D CANVAS & ZERO-GLITCH 3D <-> 2D SWITCHING ===
- Wrap the main viewport in `<div class="viewport-stage">` with responsive CSS `position: relative; flex: 0 0 auto; flex-shrink: 0; width: 100%; height: clamp(320px, 58vh, 540px); min-height: 280px; overflow: hidden; border-radius: 12px;` (and `height: clamp(260px, 46vh, 380px);` on screens `<= 768px`) so it ALWAYS fits inside laptop and split-pane screens without vertical clipping.
- Place `#view-3d` and `#view-2d` as `position: absolute; inset: 0; width: 100%; height: 100%;` children.
- Implement ONE canonical `resizeActiveView()` called on `DOMContentLoaded`, `ResizeObserver`, `window.resize`, AND inside `setViewMode(mode)`:
  - For 3D: `const w = stage.clientWidth, h = stage.clientHeight; if (w < 10 || h < 10) return; camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h); renderer.render(scene, camera);`
  - For 2D: `canvas2d.width = Math.round(w * dpr); canvas2d.height = Math.round(h * dpr); canvas2d.style.width = w + 'px'; canvas2d.style.height = h + 'px';` and ALWAYS start `render2D()` with `ctx.setTransform(dpr, 0, 0, dpr, 0, 0);`.
- Inside `setViewMode(mode)`, toggle `.hidden` (`display: none`), call `resizeActiveView()`, and immediately render one frame. Never reset physics state when toggling views!

=== 5. CHART.JS 4.6.3 4-GRAPH CONTRACT ===
- Wrap every Chart.js `<canvas>` inside `<div class="chart-wrap">` with CSS `position: relative; height: 240px; width: 100%;`.
- Use `type: 'scatter'` with `showLine: true`, `scales: { x: { type: 'linear', ... }, y: { type: 'linear', ... } }`, `animation: false`, `responsive: true`, `maintainAspectRatio: false`.
- NEVER use `data.labels` or category axes. Populate `datasets[i].data` with `{ x: Number, y: Number }` points from ONE shared `HISTORY` array (max 800 points). Update via `chart.update('none')`.

=== 6. STUDIO-GRADE TAILWIND CSS v4 DESIGN SYSTEM (ZERO CANVAS OVERLAYS) ===
- **Color & Surface Discipline (Dark Scientific Instrument Aesthetic):**
  - Body: `<body class="bg-[#050507] text-zinc-100 font-sans antialiased overflow-x-hidden selection:bg-sky-500/30">`
  - Primary card container: `bg-zinc-900/70 border border-white/[0.08] rounded-xl backdrop-blur-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]`
  - Nested recess / segmented track / telemetry tile: `bg-zinc-950/75 border border-white/[0.06] rounded-lg`
  - Keep accents disciplined: use `sky-500`/`sky-400` for primary CTA, active tabs, and slider progress; `emerald-400` for live status; `amber-400` for paused; `rose-400` for clear/destructive actions; `zinc-400`/`zinc-500` for muted labels/units. Avoid loud neon rainbow gradients.
  - Fonts: Add `<style type="text/tailwindcss">@theme { --font-sans: 'Inter', system-ui, sans-serif; --font-mono: 'JetBrains Mono', ui-monospace, monospace; }</style>` in `<head>`. Use `font-normal` (400) / `font-semibold` (600) for Inter and `font-mono font-medium tabular-nums` (500) for ALL numbers, readouts, slider values, and table cells.

- **MANDATORY Custom `<style>` Block (Copy Exact Selectors — Fixes Sliders, Scrollbars & Viewport):**
  Include ONLY these targeted CSS rules in `<style>` (never style bare `button`, `input`, `div`, or `*` padding/margin):
  ```css
  /* Slim dark scrollbars (sidebar, tables, equations) */
  * { scrollbar-width: thin; scrollbar-color: rgba(255, 255, 255, 0.16) transparent; }
  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.15); border-radius: 9999px; }
  ::-webkit-scrollbar-thumb:hover { background: rgba(255, 255, 255, 0.28); }

  /* Studio-grade custom range slider (JS sets style.setProperty('--pct', pct + '%')) */
  input[type="range"].sim-slider {
    -webkit-appearance: none; appearance: none; width: 100%; height: 4px;
    border-radius: 9999px; outline: none; cursor: pointer;
    background: linear-gradient(to right, #38bdf8 var(--pct, 50%), rgba(255, 255, 255, 0.12) var(--pct, 50%));
  }
  input[type="range"].sim-slider::-webkit-slider-thumb {
    -webkit-appearance: none; appearance: none; width: 14px; height: 14px;
    border-radius: 9999px; background: #38bdf8; border: 2px solid #09090b;
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.45), 0 2px 6px rgba(0, 0, 0, 0.6);
    transition: transform 0.12s ease, box-shadow 0.12s ease;
  }
  input[type="range"].sim-slider::-webkit-slider-thumb:hover {
    transform: scale(1.15); box-shadow: 0 0 0 4px rgba(56, 189, 248, 0.22);
  }
  input[type="range"].sim-slider::-moz-range-thumb {
    width: 14px; height: 14px; border-radius: 9999px; background: #38bdf8;
    border: 2px solid #09090b; box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.45);
    transition: transform 0.12s ease;
  }
  .viewport-stage {
    position: relative; flex: 0 0 auto; flex-shrink: 0; width: 100%;
    height: clamp(320px, 58vh, 540px); min-height: 280px; overflow: hidden;
  }
  @media (max-width: 768px) { .viewport-stage { height: clamp(260px, 46vh, 380px); } }
  .chart-wrap { position: relative; height: 240px; width: 100%; }
  ```
  In JS, write a tiny helper `updateSliderTrack(el)` that computes `((el.value - el.min) / (el.max - el.min || 1)) * 100` and sets `el.style.setProperty('--pct', pct + '%')` on init, on `input`, on preset load, and on restore defaults!

- **Canonical Tailwind Component Recipes (Use Consistently Across Every Control):**
  - **Primary CTA (`Start / Pause`):** `inline-flex items-center justify-center gap-1.5 h-8 px-3.5 rounded-lg bg-sky-500 hover:bg-sky-400 active:scale-[0.98] text-zinc-950 text-xs font-semibold transition cursor-pointer shadow-sm shadow-sky-500/20 whitespace-nowrap`
  - **Secondary Button (`Step`, `Reset`, `Replay`, `Record Run`, `Save`):** `inline-flex items-center justify-center gap-1.5 h-8 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.12] border border-white/10 text-zinc-200 text-xs font-semibold transition cursor-pointer whitespace-nowrap`
  - **Ghost Utility Button (`PNG`, `CSV`, `Fullscreen`, `Reset Cam`):** `inline-flex items-center justify-center gap-1.5 h-8 px-2.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.06] border border-transparent hover:border-white/10 text-xs font-medium transition cursor-pointer whitespace-nowrap`
  - **Segmented Control Track (`3D | 2D`, `Speed`, `Camera Presets`):** `inline-flex items-center p-0.5 rounded-lg bg-zinc-950/90 border border-white/[0.08] gap-0.5`
    - Inactive button: `px-2.5 py-1 rounded-md text-xs font-medium text-zinc-400 hover:text-zinc-200 transition cursor-pointer whitespace-nowrap`
    - Active button classes: `bg-sky-500/20 text-sky-300 ring-1 ring-inset ring-sky-400/30`
  - **Preset Chip Grid (8+ presets in sidebar):** `grid grid-cols-2 gap-1.5` where each chip is `text-left px-2.5 py-1.5 rounded-lg bg-white/[0.03] hover:bg-white/[0.08] border border-white/[0.07] text-[11px] font-medium text-zinc-300 leading-tight transition cursor-pointer truncate` (active chip adds `bg-sky-500/15 border-sky-400/40 text-sky-200`).
  - **Parameter Slider Row:** Label (`text-xs text-zinc-300`) on left + live value pill (`font-mono font-medium tabular-nums text-[11px] text-sky-300 bg-sky-500/10 border border-sky-400/20 px-1.5 py-0.5 rounded`) on right, above `<input type="range" class="sim-slider">`.
  - **Pill Toggle Switch (for non-ideal effects / vector visibility):** Use `<label class="flex items-center justify-between gap-2 py-1 cursor-pointer select-none">` with `<input type="checkbox" class="sr-only peer">` + `<span class="relative w-8 h-4.5 rounded-full bg-zinc-800 border border-white/10 peer-checked:bg-sky-500 transition after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:w-3.5 after:h-3.5 after:rounded-full after:bg-white after:transition-transform peer-checked:translate-x-3.5"></span>`.

- **Exact Layout Structure (Responsive, Zero Overflow, Zero Canvas Overlays):**
  - **Header:** `<header class="sticky top-0 z-30 min-h-14 bg-[#050507]/85 backdrop-blur-xl border-b border-white/[0.08] px-4 py-2 flex flex-wrap items-center justify-between gap-3">` — Title + status pill on left; `3D | 2D` segmented control + `PNG`, `CSV`, `Fullscreen` ghost buttons on right.
  - **Main Grid:** `<div class="max-w-[1680px] mx-auto px-3 sm:px-4 py-4 grid grid-cols-1 lg:grid-cols-[300px_minmax(0,1fr)] gap-4 items-start">`
  - **Left Sidebar (`<aside>`):** `w-full lg:sticky lg:top-[72px] lg:max-h-[calc(100vh-88px)] lg:overflow-y-auto flex flex-col gap-3 pr-0.5` containing Presets card, Parameters card, Toggles/Vectors card, and Save/Restore footer.
  - **Right Main Column (`<main class="min-w-0 flex flex-col gap-4">`):**
    1. **Viewport Card (`overflow-hidden`):**
       - `<div class="viewport-stage">` containing **ONLY** `#view-3d` and `#view-2d` — **NEVER** put any `position: absolute` telemetry box, HUD, or badge inside `.viewport-stage`.
       - **Unified Control & Camera Dock** directly below `.viewport-stage` (`border-t border-white/[0.08] bg-zinc-950/65 px-3 py-2.5 flex flex-wrap items-center justify-between gap-2.5`): transport buttons + speed segmented pills on left; camera presets segmented pills + `Auto-Follow` + `Reset Cam` + inline color vector legend dots on right.
    2. **Live Telemetry Strip:** `grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-2.5` of compact readout tiles (`px-3 py-2 rounded-lg bg-zinc-900/70 border border-white/[0.07]`).
    3. **Summary Metric Cards:** `grid grid-cols-2 lg:grid-cols-4 gap-3` KPI cards.
    4. **4 Chart.js Graphs:** `grid grid-cols-1 xl:grid-cols-2 gap-3`, each wrapped in a card with header + `<div class="chart-wrap">`.
    5. **Comparison Mode Table:** Card with `Record Run` + `Clear Runs` buttons and `<div class="overflow-x-auto"><table class="w-full text-left text-xs">...` (numeric cells `font-mono tabular-nums text-right`).
    6. **KaTeX Governing Equations:** `grid grid-cols-1 md:grid-cols-2 gap-3` cards, each equation container having `overflow-x-auto py-1`.

PRELOADED LIBRARIES:
__LIBRARY_CATALOG__"""


def build_stage2_system_prompt(
    recommended_libraries: list[str] | None = None,
    render_mode: RenderMode = "both",
) -> str:
    """Build the Stage 2 system prompt tailored to '2d', 'both', or '3d' render_mode."""
    selected = (
        list(recommended_libraries)
        if recommended_libraries is not None
        else (["katex", "tailwindcss"] if render_mode == "2d" else ["threejs", "katex", "tailwindcss"])
    )
    if "katex" not in selected:
        selected.append("katex")
    if "tailwindcss" not in selected:
        selected.append("tailwindcss")
    if render_mode == "2d":
        selected = [lib for lib in selected if lib != "threejs"]
    elif render_mode in ("3d", "both") and "threejs" not in selected and recommended_libraries is None:
        selected.append("threejs")

    catalog_text = render_catalog_prompt(selected=selected)
    prompt = _STAGE2_SYSTEM_TEMPLATE.replace("__LIBRARY_CATALOG__", catalog_text)

    if render_mode == "2d":
        prompt = prompt.replace(
            "You are a principal scientific simulation web engineer and 3D technical artist.",
            "You are a principal scientific simulation web engineer and 2D vector canvas designer.",
        )
        prompt = prompt.replace(
            "   (4) 3D Three.js r187 Studio Module (`init3D`, `sync3D`, `setCameraPreset`, `resize3D`)\n"
            "   (5) 2D Scientific Canvas Module (`init2D`, `render2D`, `resize2D`)\n"
            "   (6) Chart.js 4.6.3 4-Graph Module (`initCharts`, `pushHistoryPoint`, `updateCharts`, `clearCharts`)\n"
            "   (7) UI, HUD, Comparison Table, KaTeX, Presets, Save/Load, PNG Snapshot & CSV Export\n"
            "   (8) `DOMContentLoaded` bootstrap, `ResizeObserver`, `setViewMode('3d'|'2d')`, and ONE `requestAnimationFrame` loop with fixed-`dt` accumulator (`acc += Math.min(rawDt, 0.05) * playbackSpeed`).",
            "   (4) High-DPI 2D Scientific Canvas Module (`init2D`, `render2D`, `resize2D`)\n"
            "   (5) Chart.js 4.6.3 4-Graph Module (`initCharts`, `pushHistoryPoint`, `updateCharts`, `clearCharts`)\n"
            "   (6) UI, Telemetry, Comparison Table, KaTeX, Presets, Save/Load, PNG Snapshot & CSV Export\n"
            "   (7) `DOMContentLoaded` bootstrap, `ResizeObserver`, and ONE `requestAnimationFrame` loop with fixed-`dt` accumulator (`acc += Math.min(rawDt, 0.05) * playbackSpeed`).",
        )
        old_34_start = prompt.index("=== 3. THREE.JS r187 STUDIO REALISM CONTRACT ===")
        old_5_start = prompt.index("=== 5. CHART.JS 4.6.3 4-GRAPH CONTRACT ===")
        contract_2d = (
            "=== 3. HIGH-DPI 2D SCIENTIFIC CANVAS CONTRACT (NO THREE.JS / NO WEBGL) ===\n"
            "- **FORBIDDEN IN 2D-ONLY MODE:** NEVER reference `THREE`, `WebGLRenderer`, or `OrbitControls`.\n"
            "- Inside `<div class=\"viewport-stage\">`, render ONE crisp 2D `<canvas id=\"view-2d\" class=\"absolute inset-0 w-full h-full block\"></canvas>` (no `#view-3d`, no `3D | 2D` toggle).\n"
            "- Implement canonical `resize2D()` called on `DOMContentLoaded`, `ResizeObserver`, and `window.resize`:\n"
            "  `const rect = stage.getBoundingClientRect(); const w = Math.max(10, Math.round(rect.width)), h = Math.max(10, Math.round(rect.height)); const dpr = Math.min(window.devicePixelRatio || 1, 2);`\n"
            "  `canvas2d.width = Math.round(w * dpr); canvas2d.height = Math.round(h * dpr); canvas2d.style.width = w + 'px'; canvas2d.style.height = h + 'px';`\n"
            "  and ALWAYS begin `render2D()` with `ctx.setTransform(dpr, 0, 0, dpr, 0, 0);`.\n"
            "- **Studio 2D Visual Bar:** `#080a0f` dark lab canvas with subtle minor/major engineering grid, labeled linear axes + physical scale bar, rich apparatus geometry using linear/radial gradients and crisp strokes, continuous alpha-faded trajectory trails, scaled vector arrows with filled arrowheads & dark-pill labels, and optional interactive drag/hover readout.\n\n"
        )
        prompt = prompt[:old_34_start] + contract_2d + prompt[old_5_start:]
        prompt = prompt.replace(
            "Title + status pill on left; `3D | 2D` segmented control + `PNG`, `CSV`, `Fullscreen` ghost buttons on right.",
            "Title + status pill on left; ONLY `PNG`, `CSV`, and `Fullscreen` ghost buttons on right (**NO `3D | 2D` toggle button**).",
        )
        prompt = prompt.replace(
            "- **Unified Control & Camera Dock** directly below `.viewport-stage` (`border-t border-white/[0.08] bg-zinc-950/65 px-3 py-2.5 flex flex-wrap items-center justify-between gap-2.5`): transport buttons + speed segmented pills on left; camera presets segmented pills + `Auto-Follow` + `Reset Cam` + inline color vector legend dots on right.",
            "- **Unified Control Dock** directly below `.viewport-stage` (`border-t border-white/[0.08] bg-zinc-950/65 px-3 py-2.5 flex flex-wrap items-center justify-between gap-2.5`): transport buttons (`Start/Pause`, `Step`, `Reset`, `Replay`) + speed segmented pills on left; vector/layer toggles + inline color vector legend dots (plus `Reset View` if pan/zoom is used) on right (**NO 3D camera presets**).",
        )
    elif render_mode == "3d":
        prompt = prompt.replace(
            "   (4) 3D Three.js r187 Studio Module (`init3D`, `sync3D`, `setCameraPreset`, `resize3D`)\n"
            "   (5) 2D Scientific Canvas Module (`init2D`, `render2D`, `resize2D`)\n"
            "   (6) Chart.js 4.6.3 4-Graph Module (`initCharts`, `pushHistoryPoint`, `updateCharts`, `clearCharts`)\n"
            "   (7) UI, HUD, Comparison Table, KaTeX, Presets, Save/Load, PNG Snapshot & CSV Export\n"
            "   (8) `DOMContentLoaded` bootstrap, `ResizeObserver`, `setViewMode('3d'|'2d')`, and ONE `requestAnimationFrame` loop with fixed-`dt` accumulator (`acc += Math.min(rawDt, 0.05) * playbackSpeed`).",
            "   (4) 3D Three.js r187 Studio Module (`init3D`, `sync3D`, `setCameraPreset`, `resize3D`)\n"
            "   (5) Chart.js 4.6.3 4-Graph Module (`initCharts`, `pushHistoryPoint`, `updateCharts`, `clearCharts`)\n"
            "   (6) UI, Telemetry, Comparison Table, KaTeX, Presets, Save/Load, PNG Snapshot & CSV Export\n"
            "   (7) `DOMContentLoaded` bootstrap, `ResizeObserver`, and ONE `requestAnimationFrame` loop with fixed-`dt` accumulator (`acc += Math.min(rawDt, 0.05) * playbackSpeed`).",
        )
        old_4_start = prompt.index("=== 4. SYNCED 2D CANVAS & ZERO-GLITCH 3D <-> 2D SWITCHING ===")
        old_5_start = prompt.index("=== 5. CHART.JS 4.6.3 4-GRAPH CONTRACT ===")
        contract_3d_only = (
            "=== 4. 3D VIEWPORT & RESIZE CONTRACT (3D ONLY — NO 2D CANVAS) ===\n"
            "- **DO NOT create `#view-2d` or a `3D | 2D` toggle button.** This simulation runs strictly in 3D.\n"
            "- Wrap `<div id=\"view-3d\" class=\"absolute inset-0 w-full h-full\"></div>` inside `<div class=\"viewport-stage\">` with CSS `position: relative; flex: 0 0 auto; flex-shrink: 0; width: 100%; height: clamp(320px, 58vh, 540px); min-height: 280px; overflow: hidden; border-radius: 12px;` (and `height: clamp(260px, 46vh, 380px);` on screens `<= 768px`).\n"
            "- Implement ONE canonical `resize3D()` called on `DOMContentLoaded`, `ResizeObserver`, and `window.resize`:\n"
            "  `const w = stage.clientWidth, h = stage.clientHeight; if (w < 10 || h < 10) return; camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h); renderer.render(scene, camera);`\n\n"
        )
        prompt = prompt[:old_4_start] + contract_3d_only + prompt[old_5_start:]
        prompt = prompt.replace(
            "Title + status pill on left; `3D | 2D` segmented control + `PNG`, `CSV`, `Fullscreen` ghost buttons on right.",
            "Title + status pill on left; ONLY `PNG`, `CSV`, and `Fullscreen` ghost buttons on right (**NO `3D | 2D` toggle button**).",
        )

    return prompt


class Stage2BuildError(RuntimeError):
    """Raised when Stage 2 fails HTML extraction or Playwright validation after all attempts."""

    def __init__(self, message: str, attempt_logs: list[AttemptLog] | None = None) -> None:
        super().__init__(message)
        self.attempt_logs = attempt_logs or []


@dataclass(frozen=True)
class Stage2Result:
    """Outcome of Stage 2 HTML generation, injection, and optional validation."""

    output: Stage2Output
    attempts: int
    attempt_logs: list[AttemptLog]


def build_stage2_messages(
    brief: KnowledgeBrief,
    examples: list[dict] | None = None,  # unused: Stage 1 detailed_prompt is self-contained
    pitfalls_text: str | None = None,
    render_mode: RenderMode | None = None,
) -> list[dict[str, Any]]:
    """Construct Stage 2 prompt from Stage 1's blueprint plus past Playwright error pitfalls."""
    mode = render_mode or getattr(brief, "render_mode", "both") or "both"
    spec_text = brief.detailed_prompt.strip()
    pitfalls = format_error_pitfalls_prompt() if pitfalls_text is None else pitfalls_text.strip()
    pitfalls_block = f"\n\n---\n{pitfalls}" if pitfalls else ""

    if mode == "2d":
        closing_reminder = (
            "Remember: PURE 2D Canvas (NO Three.js/WebGL), fmt() for all decimals, String.raw for all KaTeX strings, "
            "HiDPI resize2D(), and linear {x, y} Chart.js graphs."
        )
    elif mode == "3d":
        closing_reminder = (
            "Remember: 3D ONLY (NO 2D canvas toggle), fmt() for all decimals, String.raw for all KaTeX strings, "
            "Three.js r187 with RoomEnvironment IBL, and linear {x, y} Chart.js graphs."
        )
    else:
        closing_reminder = (
            "Remember: `fmt()` for all decimals, `String.raw` for all KaTeX strings, Three.js r187 with "
            "`RoomEnvironment` IBL, linear `{x, y}` Chart.js graphs, and synced 3D <-> 2D resize."
        )

    if spec_text:
        prompt = (
            "Follow this Stage 1 engineering blueprint as the primary source of truth for scene coordinates, "
            "apparatus geometry/materials, JS state/parameter keys, presets, and 4 linear-axis charts:\n\n"
            f"{spec_text}\n\n"
            "---\n"
            "Canonical equations & SI units reference (from Stage 1 JSON):\n"
            f"{brief.model_dump_json(include={'topic', 'equations', 'numerical_method'}, indent=2)}"
            f"{pitfalls_block}\n\n"
            "Implement EVERY section faithfully in ONE self-contained raw HTML5 document starting with "
            f"`<!DOCTYPE html>` and ending with `</html>`. {closing_reminder}"
        )
    else:
        prompt = (
            "Build the complete, self-contained HTML5 simulation for this Stage 1 knowledge brief:\n\n"
            f"{brief.model_dump_json(exclude={'detailed_prompt'}, indent=2)}"
            f"{pitfalls_block}\n\n"
            f"{closing_reminder}\n"
            "Output ONLY the raw HTML document starting with <!DOCTYPE html> and ending with </html>."
        )
    return [{"role": "user", "content": prompt}]


def _infer_render_mode_from_html(
    html: str,
    brief: KnowledgeBrief | None = None,
    declared: list[str] | None = None,
) -> RenderMode:
    """Infer '2d', '3d', or 'both' from brief metadata or existing HTML structure."""
    if brief is not None and getattr(brief, "render_mode", None) in ("2d", "both", "3d"):
        return brief.render_mode
    libs_lower = {str(lib).strip().lower() for lib in (declared or ())}
    has_three = ("threejs" in libs_lower) or ("THREE." in html) or ("OrbitControls" in html)
    has_2d = ('id="view-2d"' in html) or ("id='view-2d'" in html) or ("setViewMode" in html)
    if has_three and has_2d:
        return "both"
    if has_three:
        return "3d"
    return "2d"


def _detect_libraries_from_html(
    html: str,
    declared: list[str] | None = None,
    render_mode: RenderMode | None = None,
) -> list[str]:
    """Infer required catalog libraries from existing HTML when editing."""
    libs = filter_known_libraries(list(declared or []))
    if render_mode == "2d":
        libs = [lib for lib in libs if lib != "threejs"]
    elif ("THREE." in html or "OrbitControls" in html or render_mode == "3d") and "threejs" not in libs:
        libs.append("threejs")
    if "new Chart(" in html and "chartjs" not in libs:
        libs.append("chartjs")
    if ("katex." in html or "renderMathInElement" in html or "katex" in html.lower()) and "katex" not in libs:
        libs.append("katex")
    if "tailwindcss" not in libs:
        libs.append("tailwindcss")
    if not libs:
        libs = ["katex"]
    return libs


def build_stage2_edit_messages(
    clean_html: str,
    instruction: str,
    brief: KnowledgeBrief | None = None,
    pitfalls_text: str | None = None,
) -> list[dict[str, Any]]:
    """Construct a text-only edit prompt modifying an existing simulation HTML."""
    pitfalls = format_error_pitfalls_prompt() if pitfalls_text is None else pitfalls_text.strip()
    pitfalls_block = f"\n\n---\n{pitfalls}" if pitfalls else ""
    brief_block = ""
    if brief is not None:
        brief_block = (
            "\n\n---\n"
            "Reference physics equations & parameters:\n"
            f"{brief.model_dump_json(include={'topic', 'equations', 'parameters', 'numerical_method'}, indent=2)}"
        )

    prompt = (
        "You are updating an existing self-contained HTML5 scientific simulation based on the user's "
        "text edit request below. Preserve all working physics, layout, controls, charts, KaTeX equations, "
        "`fmt()` numeric safety, and `String.raw` KaTeX formatting unless the edit explicitly asks to change them."
        f"{brief_block}"
        f"{pitfalls_block}\n\n"
        "---\n"
        f"USER EDIT REQUEST:\n{instruction}\n\n"
        "---\n"
        f"CURRENT SIMULATION HTML:\n{clean_html}\n\n"
        "Apply the requested change cleanly and return ONLY the complete updated raw HTML document "
        "starting with `<!DOCTYPE html>` and ending with `</html>`."
    )
    return [{"role": "user", "content": prompt}]


def _build_and_validate_html(
    *,
    base_messages: list[dict[str, Any]],
    system_prompt: str,
    target_libs: list[str],
    title: str,
    explanation: str,
    equations: list[str],
    client: TextGenerator,
    validator: HTMLValidator | None,
    max_attempts: int,
    stage_prefix: str = "stage2",
    db_path: Path | str | None = None,
    render_mode: RenderMode = "both",
) -> Stage2Result:
    """Shared generation + injection + Playwright validation/repair loop recording errors to SQLite."""
    settings = get_settings()
    messages = list(base_messages)
    logs: list[AttemptLog] = []

    last_error = ""
    for attempt in range(1, max_attempts + 1):
        raw_output = client.generate(
            system=system_prompt,
            messages=messages,
            temperature=settings.build_temperature,
        )
        try:
            extracted_html = extract_raw_html(raw_output)
        except ValueError as exc:
            last_error = str(exc)
            logger.warning("[%s] Attempt %d/%d HTML extraction failed: %s", stage_prefix, attempt, max_attempts, last_error)
            logs.append(AttemptLog(stage=f"{stage_prefix}_html", attempt=attempt, ok=False, error=last_error))
            if attempt < max_attempts:
                messages = [
                    base_messages[0],
                    {"role": "assistant", "content": raw_output},
                    {
                        "role": "user",
                        "content": (
                            f"Your output was not valid raw HTML ({last_error}).\n"
                            "Return ONLY the complete raw HTML document starting with "
                            "<!DOCTYPE html> and ending with </html>."
                        ),
                    },
                ]
            continue

        cleaned_for_injection = strip_injected_shell(extracted_html)
        final_html, chosen_libs = inject_security_and_libraries(cleaned_for_injection, target_libs)
        final_output = Stage2Output(
            title=title,
            explanation=explanation,
            equations=equations or [title],
            libraries=chosen_libs,
            render_mode=render_mode,
            html=final_html,
        )

        if validator is None:
            logs.append(AttemptLog(stage=stage_prefix, attempt=attempt, ok=True))
            return Stage2Result(output=final_output, attempts=attempt, attempt_logs=logs)

        val_result = validator.validate(final_html, chosen_libs)
        if val_result.ok:
            logger.info("[%s] Attempt %d/%d Playwright validation PASSED (%d chars HTML).", stage_prefix, attempt, max_attempts, len(final_html))
            logs.append(AttemptLog(stage=f"{stage_prefix}_validate", attempt=attempt, ok=True))
            return Stage2Result(output=final_output, attempts=attempt, attempt_logs=logs)

        last_error = "; ".join(val_result.errors)
        logger.warning("[%s] Attempt %d/%d Playwright validation FAILED: %s", stage_prefix, attempt, max_attempts, last_error)
        try:
            record_playwright_errors(
                val_result.errors,
                topic=title,
                libraries=chosen_libs,
                db_path=db_path,
            )
        except Exception as db_exc:
            logger.warning("Failed to record Playwright errors to SQLite: %s", db_exc)

        logs.append(AttemptLog(stage=f"{stage_prefix}_validate", attempt=attempt, ok=False, error=last_error))
        if attempt < max_attempts:
            error_bullets = "\n".join(f"- {err}" for err in val_result.errors)
            if render_mode == "2d":
                canvas_fix_hint = (
                    "- For blank/collapsed canvas or Chart errors: fix `canvas2d` HiDPI sizing (`resize2D()`, "
                    "`ctx.setTransform(dpr, 0, 0, dpr, 0, 0)`), ensure non-empty initial draw on `#view-2d`, "
                    "explicit `flex-shrink: 0; height: clamp(320px, 58vh, 540px); min-height: 280px;` on `.viewport-stage`, "
                    "and Chart.js `type: 'scatter'` with `scales.x.type = 'linear'`.\n\n"
                )
            else:
                canvas_fix_hint = (
                    "- For blank/collapsed canvas or Chart errors: use Three.js r187 `RoomEnvironment` + "
                    "`preserveDrawingBuffer: true`, explicit `flex-shrink: 0; height: clamp(320px, 58vh, 540px); "
                    "min-height: 280px;` on `.viewport-stage`, and Chart.js `type: 'scatter'` with `scales.x.type = 'linear'`.\n\n"
                )
            messages = [
                base_messages[0],
                {"role": "assistant", "content": extracted_html},
                {
                    "role": "user",
                    "content": (
                        "The simulation HTML failed validation checks with these exact errors:\n"
                        f"{error_bullets}\n\n"
                        "Fix every error above carefully:\n"
                        "- For JS SyntaxError: inspect the exact lines shown, use `String.raw\\`...\\`` for all LaTeX, "
                        "and keep `\\n` escaped inside quoted CSV strings.\n"
                        "- For runtime `.toFixed` / `undefined`: use `fmt(val, decimals)` and define `DEFAULT_PARAMS`, `PRESETS`, `PARAMS`, `STATE` cleanly.\n"
                        "- For KaTeX / `$symbol$` leaks: replace any inline `$m$` / `$$` in UI text with Unicode `(m)` and call `katex.render(String.raw\\`...\\`, el)`.\n"
                        f"{canvas_fix_hint}"
                        "Return ONLY the complete corrected raw HTML document starting with <!DOCTYPE html> "
                        "and ending with </html>."
                    ),
                },
            ]

    raise Stage2BuildError(
        f"Stage 2 failed after {max_attempts} attempts: {last_error}",
        attempt_logs=logs,
    )


def run_stage2(
    brief: KnowledgeBrief,
    client: TextGenerator,
    examples: list[dict] | None = None,
    validator: HTMLValidator | None = None,
    max_attempts: int = 3,
    db_path: Path | str | None = None,
    render_mode: RenderMode | None = None,
) -> Stage2Result:
    """Generate raw HTML in Stage 2, inject CSP/libraries, validate in Playwright, and repair."""
    mode: RenderMode = render_mode or getattr(brief, "render_mode", "both") or "both"
    target_libs = _resolve_stage2_libraries(brief, render_mode=mode)
    system_prompt = build_stage2_system_prompt(recommended_libraries=target_libs, render_mode=mode)
    pitfalls_text = format_error_pitfalls_prompt(db_path=db_path)
    base_messages = build_stage2_messages(
        brief=brief,
        examples=examples,
        pitfalls_text=pitfalls_text,
        render_mode=mode,
    )
    return _build_and_validate_html(
        base_messages=base_messages,
        system_prompt=system_prompt,
        target_libs=target_libs,
        title=brief.topic,
        explanation=brief.summary,
        equations=[eq.latex for eq in brief.equations],
        client=client,
        validator=validator,
        max_attempts=max_attempts,
        stage_prefix="stage2",
        db_path=db_path,
        render_mode=mode,
    )


def run_stage2_edit(
    current_html: str,
    instruction: str,
    client: TextGenerator,
    title: str = "Interactive Simulation",
    explanation: str = "Updated interactive simulation.",
    equations: list[str] | None = None,
    libraries: list[str] | None = None,
    brief: KnowledgeBrief | None = None,
    validator: HTMLValidator | None = None,
    max_attempts: int = 3,
    db_path: Path | str | None = None,
    render_mode: RenderMode | None = None,
) -> Stage2Result:
    """Edit an existing simulation HTML using a text-only prompt and validate in Playwright."""
    clean_html = strip_injected_shell(current_html)
    mode: RenderMode = render_mode or _infer_render_mode_from_html(
        clean_html,
        brief=brief,
        declared=libraries,
    )
    target_libs = _detect_libraries_from_html(clean_html, declared=libraries, render_mode=mode)
    system_prompt = build_stage2_system_prompt(recommended_libraries=target_libs, render_mode=mode)
    pitfalls_text = format_error_pitfalls_prompt(db_path=db_path)
    base_messages = build_stage2_edit_messages(
        clean_html=clean_html,
        instruction=instruction,
        brief=brief,
        pitfalls_text=pitfalls_text,
    )
    resolved_equations = list(equations or [])
    if not resolved_equations and brief is not None:
        resolved_equations = [eq.latex for eq in brief.equations]
    return _build_and_validate_html(
        base_messages=base_messages,
        system_prompt=system_prompt,
        target_libs=target_libs,
        title=brief.topic if brief is not None else title,
        explanation=brief.summary if brief is not None else explanation,
        equations=resolved_equations,
        client=client,
        validator=validator,
        max_attempts=max_attempts,
        stage_prefix="stage2_edit",
        db_path=db_path,
        render_mode=mode,
    )
