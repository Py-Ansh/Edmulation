"""Stage 2: Convert a KnowledgeBrief into a validated, CSP-hardened raw HTML5 simulation."""

from dataclasses import dataclass
import re

from .client import TextGenerator
from .config import get_settings
from .libraries import inject_security_and_libraries, render_catalog_prompt
from .schemas import AttemptLog, KnowledgeBrief, Stage2Output
from .validator import HTMLValidator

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
    """Derive Stage 2 library names from the Stage 1 brief, ensuring katex when equations exist."""
    libs = list(brief.recommended_libraries or [])
    if brief.equations and "katex" not in libs:
        libs.append("katex")
    if not libs:
        libs = ["katex"]
    return libs


def build_stage2_system_prompt(recommended_libraries: list[str] | None = None) -> str:
    """Build the Stage 2 system prompt demanding raw HTML5 Canvas + dark-lab polish."""
    selected = list(recommended_libraries) if recommended_libraries is not None else ["katex"]
    if "katex" not in selected:
        selected.append("katex")
    catalog_text = render_catalog_prompt(selected=selected)

    return f"""You are a senior interactive science and mathematics simulation engineer.
Given a Stage 1 JSON knowledge brief and one unescaped reference simulation, build a visually polished, bug-free, dark-theme 2D HTML5 Canvas simulation matching the reference lab style.

OUTPUT FORMAT (CRITICAL):
- Output RAW HTML ONLY — start directly with `<!DOCTYPE html>` and end with `</html>`.
- Do NOT wrap the output in JSON and do NOT add markdown fences or commentary outside the HTML.
- Use standalone vanilla HTML5 `<canvas>` + CSS + JavaScript with `ResizeObserver` + `window.devicePixelRatio` HiDPI scaling (do NOT reference external helper libraries that aren't in your `<script>`).

DARK-LAB DESIGN SYSTEM:
1. CSS tokens & responsive shell:
   - Exact variables: `--bg:#0b1120; --panel:#111827; --border:#1f2937; --text:#f8fafc; --muted:#94a3b8; --accent:#38bdf8; --emerald:#22c55e; --amber:#f59e0b; --danger:#ef4444;`
   - `<header>`: concise `<h1>` title, 1-line governing formula subtitle, and Play/Pause + Reset + domain-specific action buttons (e.g. Vectors: ON, Fire, Drop).
   - `.workspace`: `display: grid; grid-template-columns: 1fr 340px; min-height: 0;` (collapsing cleanly under `@media (max-width: 860px)`).
2. Left `.stage-col`:
   - Main interactive `<canvas>` inside `.canvas-wrap` using `ResizeObserver` and `ctx.setTransform(dpr, 0, 0, dpr, 0, 0)`.
   - Whenever `visualization.graphs` is non-empty, include a `.plot-wrap` `<canvas>` showing a live graph with `niceStep` numbered ticks, subtle gridlines (`rgba(148,163,184,0.14)`), axis labels with units, zero line, and a live moving state dot.
3. Right `.sidebar` (`overflow-y: auto`):
   - 2-column `.telemetry-grid` of `.stat-card`s displaying all derived quantities formatted cleanly with units.
   - Optional `.energy-box` progress bars (e.g. KE / PE / Total) when energy or fractions apply.
   - `.control-group` range sliders for every parameter in the brief (with live formatted value + unit labels) plus `.presets` buttons where helpful.
   - `.math-card` (`#0b1120` card with `#1f2937` border): render every governing equation on `DOMContentLoaded` using `if (window.katex) {{ katex.render(latex, el, {{ displayMode: true, throwOnError: false }}); }}` (never leave raw `$$` in visible text!) plus a clean symbol + SI unit list. Style `.katex {{ color: #f8fafc; font-size: 0.96em; }}`.
   - Compact 2-line `.tip-box` ("Observe / Try this").

VISUAL POLISH & ZERO-BUG PHYSICS GUARDRAILS:
- Start alive immediately on load with realistic active defaults (never a blank or zero-motion screen).
- Use radial gradients on particles/bobs, translucent fills for glass/liquids, fading motion trails, dashed reference lines, labeled `drawArrow()` vectors, and on-canvas callouts (e.g. apex, threshold, equivalence markers).
- Compute dynamic `scale`, `toX`, `toY` from `(W, H)` and parameter `[min, max]` extremes so objects NEVER clip off-canvas or collide with walls at ANY slider setting.
- Positive radii/widths only (`Math.max(..., 1)` on widths/radii/coils); convert degrees to radians before `Math.sin`/`Math.cos`; guard divisions with `Math.max(..., 1e-6)`.
- Clamp frame `dt = Math.min((now - last) / 1000, 0.05)` and run 2-3 RK4 substeps for ODEs (zero `NaN` or `Infinity`).
- NEVER write `<script src=...>` or `<link href=...>` tags, and NEVER make network calls (`fetch`, `XMLHttpRequest`, `WebSocket`). The server injects CSP and pinned KaTeX tags automatically.

{catalog_text}"""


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


def _format_examples_section(examples: list[dict] | None) -> str:
    """Include ONLY the single closest reference simulation's raw unescaped HTML."""
    if not examples:
        return ""
    top = examples[0]
    raw_html = (
        (top.get("output") or {}).get("html")
        or top.get("html")
        or ""
    ).strip()
    if not raw_html:
        return ""
    topic_label = top.get("topic") or "Reference Lab"
    return (
        f"\n\nReference HTML simulation ({topic_label}) — match this dark-lab layout, "
        f"CSS polish, HiDPI canvas setup, and interactive quality:\n\n{raw_html}"
    )


def build_stage2_messages(
    brief: KnowledgeBrief,
    examples: list[dict] | None = None,
) -> list[dict[str, str]]:
    """Construct the initial Stage 2 prompt requesting raw HTML only."""
    examples_text = _format_examples_section(examples)
    prompt = (
        "Build the complete, self-contained HTML5 simulation for this Stage 1 knowledge brief:\n\n"
        f"{brief.model_dump_json(indent=2)}"
        f"{examples_text}\n\n"
        "Output ONLY the raw HTML document starting with <!DOCTYPE html> and ending with </html>."
    )
    return [{"role": "user", "content": prompt}]


def run_stage2(
    brief: KnowledgeBrief,
    client: TextGenerator,
    examples: list[dict] | None = None,
    validator: HTMLValidator | None = None,
    max_attempts: int = 3,
) -> Stage2Result:
    """Generate raw HTML in Stage 2, inject CSP/libraries, validate in Playwright, and repair."""
    settings = get_settings()
    target_libs = _resolve_stage2_libraries(brief)
    system_prompt = build_stage2_system_prompt(recommended_libraries=target_libs)
    base_messages = build_stage2_messages(brief=brief, examples=examples)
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
            logs.append(AttemptLog(stage="stage2_html", attempt=attempt, ok=False, error=last_error))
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

        final_html, chosen_libs = inject_security_and_libraries(extracted_html, target_libs)
        final_output = Stage2Output(
            title=brief.topic,
            explanation=brief.summary,
            equations=[eq.latex for eq in brief.equations],
            libraries=chosen_libs,
            html=final_html,
        )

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
            error_bullets = "\n".join(f"- {err}" for err in val_result.errors)
            # Fresh 3-turn repair context (do not stack previous failed HTML turns).
            messages = [
                base_messages[0],
                {"role": "assistant", "content": extracted_html},
                {
                    "role": "user",
                    "content": (
                        "The simulation HTML failed headless browser checks with these errors:\n"
                        f"{error_bullets}\n\n"
                        "Fix every error above (check JS initialization order, `if (window.katex)` math rendering, "
                        "zero NaN values, slider/button handlers, and initial canvas/plot drawing) while keeping "
                        "the dark-lab layout and physics intact. Return ONLY the corrected raw HTML document "
                        "starting with <!DOCTYPE html> and ending with </html>."
                    ),
                },
            ]

    raise Stage2BuildError(
        f"Stage 2 failed after {max_attempts} attempts: {last_error}",
        attempt_logs=logs,
    )
