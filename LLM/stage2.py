"""Stage 2: Build a self-contained, CSP-hardened raw HTML5 simulation from Stage 1's prompt."""

from dataclasses import dataclass
import logging
import re

from .client import TextGenerator
from .config import get_settings
from .libraries import inject_security_and_libraries, render_catalog_prompt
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
    """Derive library names from the Stage 1 brief so all required globals are preloaded."""
    libs = list(brief.recommended_libraries or [])
    if brief.equations and "katex" not in libs:
        libs.append("katex")
    if brief.visualization.graphs and "chartjs" not in libs:
        libs.append("chartjs")
    if not libs:
        libs = ["katex"]
    return libs


def build_stage2_system_prompt(recommended_libraries: list[str] | None = None) -> str:
    """Build the Stage 2 system prompt instructing faithful implementation of Stage 1's spec."""
    selected = list(recommended_libraries) if recommended_libraries is not None else ["katex"]
    if "katex" not in selected:
        selected.append("katex")
    catalog_text = render_catalog_prompt(selected=selected)

    return f"""You are a senior scientific simulation web engineer.
Implement the complete specification prompt provided by the user as ONE standalone, bug-free HTML5 file.

OUTPUT FORMAT & SECURITY RULES (CRITICAL):
1. Output RAW HTML ONLY — start directly with `<!DOCTYPE html>` and end with `</html>`. Do NOT wrap in JSON or prose.
2. NEVER write `<script src=...>` or `<link href=...>` tags (do NOT include Tailwind CDN, FontAwesome CDN, or external stylesheets/scripts). The server automatically injects CSP and the pinned scripts/styles for the preloaded libraries below.
3. Because Tailwind CDN and FontAwesome CDN are NOT loaded under strict CSP (`connect-src 'none'`), write all layout, dark-glass cards (`.glass-card`, `.glass-input`, `.btn-white`, `.btn-secondary-glass`), responsive grids, and icons using **pure CSS3** and inline SVG or clean Unicode symbols (never rely on Tailwind utility classes or `fa-*` icon classes).
4. NEVER make network requests (`fetch`, `XMLHttpRequest`, `WebSocket`).
5. **CSS Layout & Canvas Sizing (CRITICAL — Prevent 0px Collapse):**
   - Never let a flex column shrink your main viewport! Give the main simulation canvas container explicit `flex: 0 0 auto; flex-shrink: 0; min-height: 460px; height: 520px; width: 100%;` (before summary cards and charts below it) so `clientWidth` and `clientHeight` are ALWAYS >= 460px before Three.js or 2D Canvas initializes.
   - Give `<header>` `min-height: 56px; height: auto; flex-wrap: wrap; gap: 0.5rem;` and compact `white-space: nowrap;` buttons so the top bar never crowds or wraps awkwardly at 1280px width.
6. Wait for `DOMContentLoaded` before initializing `THREE`, `Chart`, and `katex.render(...)`. Ensure 3D apparatus pieces share coherent heights and alignment with `OrbitControls.target` aimed at the center of the experiment, and make all 4 Chart.js graphs use `{{x, y}}` numeric points with `scales.x.type = 'linear'` and `animation: false`. Always guard `.toFixed()` calls with `Number.isFinite(Number(v))` (especially inside `requestAnimationFrame`, HUD readouts, and Chart.js tick/tooltip callbacks) so `undefined.toFixed` can never throw.
7. **ZERO Raw `$` or `$$` in Visible UI Text (CRITICAL):**
   Never write `$m$`, `$k$`, `$\zeta$`, `$\lambda$`, or `$$...$$` anywhere inside parameter labels, slider headers, HUD metrics, summary cards, comparison tables, or Chart.js titles/axes/tooltips. Always write plain Unicode symbols (`Mass (m)`, `Wavelength (λ)`, `Damping Ratio (ζ)`), and render equations exclusively via `katex.render(latex, elem, {{ displayMode: true, throwOnError: false }})`.

PRELOADED LIBRARIES (already available globally when your inline <script> runs):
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


def build_stage2_messages(
    brief: KnowledgeBrief,
    examples: list[dict] | None = None,  # unused: Stage 1 detailed_prompt is self-contained
) -> list[dict[str, str]]:
    """Construct Stage 2 prompt directly from Stage 1's detailed specification prompt."""
    spec_text = brief.detailed_prompt.strip()
    if spec_text:
        prompt = (
            f"{spec_text}\n\n"
            "---\n"
            "Structured physics reference (equations, parameters, numerical dt):\n"
            f"{brief.model_dump_json(exclude={'detailed_prompt'}, indent=2)}\n\n"
            "Implement EVERY requirement in the specification prompt above cleanly using pure CSS3 "
            "(no Tailwind CDN or FontAwesome CDN) and the preloaded global libraries. "
            "Output ONLY the raw HTML document starting with <!DOCTYPE html> and ending with </html>."
        )
    else:
        prompt = (
            "Build the complete, self-contained HTML5 simulation for this Stage 1 knowledge brief:\n\n"
            f"{brief.model_dump_json(exclude={'detailed_prompt'}, indent=2)}\n\n"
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
            logger.warning("[Stage2] Attempt %d/%d HTML extraction failed: %s", attempt, max_attempts, last_error)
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
            logger.info("[Stage2] Attempt %d/%d Playwright validation PASSED (%d chars HTML).", attempt, max_attempts, len(final_html))
            logs.append(AttemptLog(stage="stage2_validate", attempt=attempt, ok=True))
            return Stage2Result(output=final_output, attempts=attempt, attempt_logs=logs)

        last_error = "; ".join(val_result.errors)
        logger.warning("[Stage2] Attempt %d/%d Playwright validation FAILED: %s", attempt, max_attempts, last_error)
        logs.append(AttemptLog(stage="stage2_validate", attempt=attempt, ok=False, error=last_error))
        if attempt < max_attempts:
            error_bullets = "\n".join(f"- {err}" for err in val_result.errors)
            messages = [
                base_messages[0],
                {"role": "assistant", "content": extracted_html},
                {
                    "role": "user",
                    "content": (
                        "The simulation HTML failed headless browser checks with these errors:\n"
                        f"{error_bullets}\n\n"
                        "Fix every error above (check DOMContentLoaded init order, KaTeX rendering, "
                        "OrbitControls/Chart initialization, zero NaN values, slider/button handlers, "
                        "and non-blank canvas/chart height) while keeping the full specification intact. "
                        "Return ONLY the corrected raw HTML document starting with <!DOCTYPE html> "
                        "and ending with </html>."
                    ),
                },
            ]

    raise Stage2BuildError(
        f"Stage 2 failed after {max_attempts} attempts: {last_error}",
        attempt_logs=logs,
    )
