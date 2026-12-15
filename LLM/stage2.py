"""Stage 2: Convert a KnowledgeBrief into a validated, CSP-hardened HTML simulation."""

from dataclasses import dataclass
import json

from pydantic import ValidationError

from .client import TextGenerator
from .config import get_settings
from .libraries import inject_security_and_libraries, render_catalog_prompt
from .research.stage1 import extract_json_object
from .schemas import AttemptLog, KnowledgeBrief, Stage2Output
from .validator import HTMLValidator

SIM_HELPERS_DOCS = """Built-in inline helper library (loaded globally as `SimHelpers` and top-level functions):
- `setupCanvas(canvasOrId, { width, height })` -> `{ canvas, ctx, width, height, clear(bg), resize() }`
- `rk4(stateArray, dt, derivFn, t)` -> `nextStateArray`
- `drawAxes(ctx, { width, height, padding, xMin, xMax, yMin, yMax, xLabel, yLabel, ticks })`"""


def build_stage2_system_prompt(recommended_libraries: list[str] | None = None) -> str:
    """Build a thorough Stage 2 prompt using full catalog & all retrieved reference labs."""
    catalog_text = render_catalog_prompt(selected=None)

    return f"""You are a senior interactive science and mathematics simulation engineer.
Given a Stage 1 JSON brief and 3 full reference simulations, build a sleek dark-theme HTML5 interactive lab that obeys the physics/math equations strictly and matches the polish of the reference labs.

Return ONLY valid JSON (no markdown fences, no commentary outside JSON):
{{"title":"...","explanation":"...","equations":["LaTeX..."],"libraries":["katex"],"html":"<!DOCTYPE html>..."}}

DESIGN & ENGINEERING STANDARDS (MATCH THE REFERENCE LABS):
1. **Libraries (`"libraries"`):**
   - Use pure HTML5 `<canvas>` + CSS + vanilla JS for all 2D scenes, animations, energy bars, and plots (matching the reference examples), PLUS `"katex"` in `"libraries"` for textbook-crisp LaTeX equations.
   - Add `"threejs"` only if 3D rendering is genuinely needed.
   - NEVER write `<script src=...>` or `<link href=...>` tags in `html`, and NEVER make network requests (`fetch`, `XMLHttpRequest`, `WebSocket`).

2. **Dark-Lab Theme & Layout:**
   - Exact CSS tokens: `--bg:#0b1120; --panel:#111827; --border:#1f2937; --text:#f8fafc; --muted:#94a3b8; --accent:#38bdf8; --emerald:#22c55e; --amber:#f59e0b; --danger:#ef4444;`
   - `<header>`: concise `<h1>` title, clean governing formula subtitle, and crisp action buttons (Play/Pause, Reset, plus toggles/actions like Vectors: ON).
   - `.workspace` (`grid-template-columns: 1fr 350px; min-height: 0;`, collapsing cleanly under `@media (max-width:860px)`):
     * Left `.stage-col`: HiDPI `<canvas>` using `ResizeObserver` + `devicePixelRatio`. When `visualization.graphs` is non-empty, include `.plot-wrap` with a second `<canvas>` featuring **numbered tick marks (`niceStep`), gridlines (`rgba(148,163,184,0.14)`), axis labels with units, zero line, and live marker** (just like `projectile_motion` and `acid_base_titration`!).
     * Right `.sidebar` (`overflow-y:auto`):
       - `.telemetry-grid` `.stat-card`s for every derived quantity formatted cleanly with units.
       - Optional `.energy-box` bars (KE/PE/Total or fractions) when energy/proportions apply.
       - `.control-group` range sliders for every parameter (`min..max`, live `lbl...` value+unit span) + helpful `.presets` buttons.
       - `.math-card` (`#0b1120` box): render EVERY equation from the brief using `katex.render(tex, el, {{displayMode:true, throwOnError:false}})` inside `DOMContentLoaded`, plus symbol + SI unit definitions (`.katex {{color:#f8fafc; font-size:0.96em;}}`).
       - `.tip-box` explaining key intuition, assumptions, or limits.

3. **Zero-Bug Geometry & Physics (CRITICAL):**
   - **Dynamic world-to-pixel bounds:** Compute `scale`, `toX`, `toY` from `(W, H)` and the parameter `[min, max]` extremes so moving objects (blocks, springs, pendulums, pistons, waves, orbits) NEVER touch walls or clip off-canvas at ANY slider value!
   - **Positive geometry only:** Never pass negative radius/width to `arc`, `strokeRect`, or spring coils.
   - **Exact math & units:** Convert degrees to radians before trig calls, guard divisions with `Math.max(..., 1e-6)`, clamp frame `dt = Math.min((now-last)/1000, 0.05)` with 2-4 RK4/Verlet substeps, and render immediately on `DOMContentLoaded` (zero `NaN`/`Infinity`).

{catalog_text}

{SIM_HELPERS_DOCS}"""


class Stage2BuildError(RuntimeError):
    """Raised when Stage 2 fails schema or Playwright validation after all repair attempts."""

    def __init__(self, message: str, attempt_logs: list[AttemptLog] | None = None) -> None:
        super().__init__(message)
        self.attempt_logs = attempt_logs or []


@dataclass(frozen=True)
class Stage2Result:
    """Outcome of Stage 2 HTML generation, injection, and optional validation."""

    output: Stage2Output
    attempts: int
    attempt_logs: list[AttemptLog]


def _format_examples_section(examples: list[dict] | None) -> str:
    if not examples:
        return ""
    chunks = [
        "Reference examples (match this exact dark-lab UI structure, canvas quality, and code patterns):"
    ]
    for idx, ex in enumerate(examples, start=1):
        chunks.append(f"Example {idx}:\n{json.dumps(ex, ensure_ascii=False)}")
    return "\n\n" + "\n\n".join(chunks)


def build_stage2_messages(
    brief: KnowledgeBrief,
    examples: list[dict] | None = None,
) -> list[dict[str, str]]:
    """Construct initial user messages for Stage 2."""
    examples_text = _format_examples_section(examples)
    prompt = (
        "Build the complete simulation for this Stage 1 knowledge brief:\n\n"
        f"{brief.model_dump_json(indent=2)}"
        f"{examples_text}\n\n"
        "Return ONLY the JSON object with keys: title, explanation, equations, libraries, html."
    )
    return [{"role": "user", "content": prompt}]


def run_stage2(
    brief: KnowledgeBrief,
    client: TextGenerator,
    examples: list[dict] | None = None,
    validator: HTMLValidator | None = None,
    max_attempts: int = 3,
) -> Stage2Result:
    """Generate Stage 2 HTML, validate with Playwright (if provided), and auto-repair up to max_attempts."""
    settings = get_settings()
    system_prompt = build_stage2_system_prompt(recommended_libraries=brief.recommended_libraries)
    messages = build_stage2_messages(brief=brief, examples=examples)
    logs: list[AttemptLog] = []

    last_error = ""
    for attempt in range(1, max_attempts + 1):
        raw_output = client.generate(
            system=system_prompt,
            messages=messages,
            temperature=settings.build_temperature,
        )
        try:
            payload = extract_json_object(raw_output)
            parsed = Stage2Output.model_validate(payload)
            final_html, chosen_libs = inject_security_and_libraries(parsed.html, parsed.libraries)
            final_output = Stage2Output(
                title=parsed.title,
                explanation=parsed.explanation,
                equations=parsed.equations,
                libraries=chosen_libs,
                html=final_html,
            )
        except (json.JSONDecodeError, ValueError, ValidationError) as exc:
            last_error = str(exc)
            logs.append(AttemptLog(stage="stage2_schema", attempt=attempt, ok=False, error=last_error))
            if attempt < max_attempts:
                messages.append({"role": "assistant", "content": raw_output})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your Stage 2 JSON failed validation:\n{last_error}\n\n"
                            "Fix the JSON structure and ensure all required keys "
                            "(title, explanation, equations, libraries, html) are valid. "
                            "Return ONLY the corrected JSON object."
                        ),
                    }
                )
            continue

        if validator is None:
            logs.append(AttemptLog(stage="stage2", attempt=attempt, ok=True))
            return Stage2Result(output=final_output, attempts=attempt, attempt_logs=logs)

        val_result = validator.validate(final_html, chosen_libs)
        if val_result.ok:
            logs.append(AttemptLog(stage="stage2_validate", attempt=attempt, ok=True))
            return Stage2Result(output=final_output, attempts=attempt, attempt_logs=logs)

        last_error = "; ".join(val_result.errors)
        logs.append(AttemptLog(stage="stage2_validate", attempt=attempt, ok=False, error=last_error))
        if attempt < max_attempts:
            messages.append({"role": "assistant", "content": raw_output})
            error_bullets = "\n".join(f"- {err}" for err in val_result.errors)
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "The simulation HTML failed headless browser checks with these errors:\n"
                        f"{error_bullets}\n\n"
                        "Fix every error above (check JS init order, KaTeX rendering, zero NaN values, "
                        "interactive slider/button handlers, and initial canvas/plot drawing) while keeping "
                        "the dark-lab layout and physics intact. Return ONLY the corrected JSON object."
                    ),
                }
            )

    raise Stage2BuildError(
        f"Stage 2 failed after {max_attempts} attempts: {last_error}",
        attempt_logs=logs,
    )
