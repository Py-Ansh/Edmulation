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
from .schemas import AttemptLog, KnowledgeBrief, Stage2Output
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


def _resolve_stage2_libraries(brief: KnowledgeBrief) -> list[str]:
    """Derive library names from the Stage 1 brief and detailed blueprint."""
    libs = list(brief.recommended_libraries or [])
    spec = brief.detailed_prompt or ""
    if brief.equations and "katex" not in libs:
        libs.append("katex")
    if brief.visualization.graphs and "chartjs" not in libs:
        libs.append("chartjs")
    if (
        ("THREE." in spec or "OrbitControls" in spec or "threejs" in spec.lower())
        and "threejs" not in libs
    ):
        libs.append("threejs")
    if not libs:
        libs = ["katex"]
    return libs


_STAGE2_SYSTEM_TEMPLATE = r"""You are a principal scientific simulation web engineer and 3D technical artist.
Implement the Stage 1 blueprint as ONE studio-grade, physically accurate, bug-free standalone HTML5 file.

=== 1. OUTPUT & SECURITY CONTRACT (NON-NEGOTIABLE) ===
- Output RAW HTML ONLY: start with `<!DOCTYPE html>` and end with `</html>`. No prose, no JSON wrapper, no markdown fences.
- NEVER write `<script src=...>` or `<link href=...>`. NEVER reference Tailwind CDN, FontAwesome CDN, Google Fonts, or external images/HDRIs/fonts.
- NEVER call `fetch`, `XMLHttpRequest`, `WebSocket`, or `import(...)`.
- Write ALL styling in pure CSS3 inside `<style>` and ALL icons as clean inline `<svg>` or Unicode symbols.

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
- Wrap the main viewport in `<div class="viewport-stage">` with CSS `position: relative; flex: 0 0 auto; flex-shrink: 0; width: 100%; height: 540px; min-height: 480px; overflow: hidden; border-radius: 12px;`.
- Place `#view-3d` and `#view-2d` as `position: absolute; inset: 0; width: 100%; height: 100%;` children.
- Implement ONE canonical `resizeActiveView()` called on `DOMContentLoaded`, `ResizeObserver`, `window.resize`, AND inside `setViewMode(mode)`:
  - For 3D: `const w = stage.clientWidth, h = stage.clientHeight; if (w < 10 || h < 10) return; camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h); renderer.render(scene, camera);`
  - For 2D: `canvas2d.width = Math.round(w * dpr); canvas2d.height = Math.round(h * dpr); canvas2d.style.width = w + 'px'; canvas2d.style.height = h + 'px';` and ALWAYS start `render2D()` with `ctx.setTransform(dpr, 0, 0, dpr, 0, 0);`.
- Inside `setViewMode(mode)`, toggle `.hidden` (`display: none`), call `resizeActiveView()`, and immediately render one frame. Never reset physics state when toggling views!

=== 5. CHART.JS 4.6.3 4-GRAPH CONTRACT ===
- Wrap every Chart.js `<canvas>` inside `<div class="chart-wrap">` with CSS `position: relative; height: 240px; width: 100%;`.
- Use `type: 'scatter'` with `showLine: true`, `scales: { x: { type: 'linear', ... }, y: { type: 'linear', ... } }`, `animation: false`, `responsive: true`, `maintainAspectRatio: false`.
- NEVER use `data.labels` or category axes. Populate `datasets[i].data` with `{ x: Number, y: Number }` points from ONE shared `HISTORY` array (max 800 points). Update via `chart.update('none')`.

=== 6. PURE CSS3 DARK-GLASS LAYOUT STANDARD ===
- Background `#050507`, glass card `background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.09); border-radius: 12px; backdrop-filter: blur(12px);`.
- Header: `min-height: 56px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 16px;` with `white-space: nowrap` compact buttons.
- Main grid: `display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 16px;` (collapsing cleanly below 960px).
- Apply `font-variant-numeric: tabular-nums;` to all HUD values, slider readouts, summary cards, and comparison cells.

PRELOADED LIBRARIES:
__LIBRARY_CATALOG__"""


def build_stage2_system_prompt(recommended_libraries: list[str] | None = None) -> str:
    """Build the Stage 2 system prompt instructing faithful implementation of Stage 1's spec."""
    selected = list(recommended_libraries) if recommended_libraries is not None else ["katex"]
    if "katex" not in selected:
        selected.append("katex")
    catalog_text = render_catalog_prompt(selected=selected)
    return _STAGE2_SYSTEM_TEMPLATE.replace("__LIBRARY_CATALOG__", catalog_text)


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
) -> list[dict[str, Any]]:
    """Construct Stage 2 prompt from Stage 1's blueprint plus past Playwright error pitfalls."""
    spec_text = brief.detailed_prompt.strip()
    pitfalls = format_error_pitfalls_prompt() if pitfalls_text is None else pitfalls_text.strip()
    pitfalls_block = f"\n\n---\n{pitfalls}" if pitfalls else ""

    if spec_text:
        prompt = (
            "Follow this Stage 1 engineering blueprint as the primary source of truth for 3D coordinates, "
            "materials, 2D canvas rendering, JS state/parameter keys, presets, and 4 linear-axis charts:\n\n"
            f"{spec_text}\n\n"
            "---\n"
            "Canonical equations & SI units reference (from Stage 1 JSON):\n"
            f"{brief.model_dump_json(include={'topic', 'equations', 'numerical_method'}, indent=2)}"
            f"{pitfalls_block}\n\n"
            "Implement EVERY section faithfully in ONE self-contained raw HTML5 document starting with "
            "`<!DOCTYPE html>` and ending with `</html>`. Remember: `fmt()` for all decimals, `String.raw` "
            "for all KaTeX strings, Three.js r187 with `RoomEnvironment` IBL, linear `{x, y}` Chart.js graphs, "
            "and synced 3D <-> 2D resize."
        )
    else:
        prompt = (
            "Build the complete, self-contained HTML5 simulation for this Stage 1 knowledge brief:\n\n"
            f"{brief.model_dump_json(exclude={'detailed_prompt'}, indent=2)}"
            f"{pitfalls_block}\n\n"
            "Output ONLY the raw HTML document starting with <!DOCTYPE html> and ending with </html>."
        )
    return [{"role": "user", "content": prompt}]


def _detect_libraries_from_html(html: str, declared: list[str] | None = None) -> list[str]:
    """Infer required catalog libraries from existing HTML when editing."""
    libs = filter_known_libraries(list(declared or []))
    if ("THREE." in html or "OrbitControls" in html) and "threejs" not in libs:
        libs.append("threejs")
    if "new Chart(" in html and "chartjs" not in libs:
        libs.append("chartjs")
    if ("katex." in html or "renderMathInElement" in html or "katex" in html.lower()) and "katex" not in libs:
        libs.append("katex")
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
                        "- For blank/collapsed canvas or Chart errors: use Three.js r187 `RoomEnvironment` + `preserveDrawingBuffer: true`, explicit `flex-shrink: 0; min-height: 480px;` on viewport, and Chart.js `type: 'scatter'` with `scales.x.type = 'linear'`.\n\n"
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
) -> Stage2Result:
    """Generate raw HTML in Stage 2, inject CSP/libraries, validate in Playwright, and repair."""
    target_libs = _resolve_stage2_libraries(brief)
    system_prompt = build_stage2_system_prompt(recommended_libraries=target_libs)
    pitfalls_text = format_error_pitfalls_prompt(db_path=db_path)
    base_messages = build_stage2_messages(
        brief=brief,
        examples=examples,
        pitfalls_text=pitfalls_text,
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
) -> Stage2Result:
    """Edit an existing simulation HTML using a text-only prompt and validate in Playwright."""
    clean_html = strip_injected_shell(current_html)
    target_libs = _detect_libraries_from_html(clean_html, declared=libraries)
    system_prompt = build_stage2_system_prompt(recommended_libraries=target_libs)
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
    )
