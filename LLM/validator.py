"""Headless Playwright validator for generated simulation HTML pages."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Protocol

from .libraries import LIBRARY_CATALOG


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of running a generated HTML page inside headless Chromium."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    missing_globals: list[str] = field(default_factory=list)


class HTMLValidator(Protocol):
    """Protocol satisfied by PlaywrightValidator and test doubles."""

    def validate(self, html: str, declared_libraries: list[str]) -> ValidationResult:
        """Validate rendered HTML and return structured diagnostics."""


_DOM_CHECK_JS = r"""(expectedGlobals) => {
  const missingGlobals = [];
  for (const g of expectedGlobals) {
    if (typeof window[g] === 'undefined') {
      missingGlobals.push(g);
    }
  }
  if (expectedGlobals.includes('THREE') && window.THREE && typeof window.THREE.OrbitControls === 'undefined') {
    missingGlobals.push('THREE.OrbitControls');
  }

  const bodyText = document.body ? (document.body.innerText || '') : '';
  const hasRawDoubleDollar = bodyText.includes('$$');
  const hasRawInlineDollarLatex = /\$[A-Za-z\\][^$\n]{0,30}\$/.test(bodyText);
  const katexNodes = document.querySelectorAll('.katex').length;
  const katexErrors = document.querySelectorAll('.katex-error').length;

  const canvases = Array.from(document.querySelectorAll('canvas'));
  const svgs = Array.from(document.querySelectorAll('svg'));

  const isVisibleInLayout = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const cs = getComputedStyle(cur);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) {
        return false;
      }
      cur = cur.parentElement;
    }
    return true;
  };

  const isClippedByTinyOverflowAncestor = (el) => {
    let cur = el.parentElement;
    while (cur && cur.nodeType === 1 && cur !== document.body && cur !== document.documentElement) {
      const cs = getComputedStyle(cur);
      const clips =
        cs.overflow === 'hidden' ||
        cs.overflow === 'clip' ||
        cs.overflowY === 'hidden' ||
        cs.overflowY === 'clip';
      if (clips) {
        const pr = cur.getBoundingClientRect();
        if (pr.width < 40 || pr.height < 40) {
          return true;
        }
      }
      cur = cur.parentElement;
    }
    return false;
  };

  let hasVisibleVisual = false;
  let hasDrawnVisual = false;
  const collapsedCanvases = [];

  for (const canvas of canvases) {
    const rect = canvas.getBoundingClientRect();
    const visible = isVisibleInLayout(canvas);
    if (
      visible &&
      (rect.width < 40 ||
        rect.height < 40 ||
        canvas.width === 0 ||
        canvas.height === 0 ||
        isClippedByTinyOverflowAncestor(canvas))
    ) {
      collapsedCanvases.push(canvas.id || canvas.className || 'viewport-canvas');
    }
    if (rect.width >= 40 && rect.height >= 40 && canvas.width > 0 && canvas.height > 0) {
      hasVisibleVisual = true;
      const ctx = canvas.getContext('2d');
      if (ctx) {
        try {
          const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
          const r0 = data[0], g0 = data[1], b0 = data[2], a0 = data[3];
          // Sample ~4,000 pixels evenly across the full canvas (not just top-left).
          const totalPixels = Math.floor(data.length / 4);
          const pixelStep = Math.max(1, Math.floor(totalPixels / 4000));
          for (let p = 0; p < totalPixels; p += pixelStep) {
            const i = p * 4;
            if (
              Math.abs(data[i] - r0) > 4 ||
              Math.abs(data[i + 1] - g0) > 4 ||
              Math.abs(data[i + 2] - b0) > 4 ||
              Math.abs(data[i + 3] - a0) > 4
            ) {
              hasDrawnVisual = true;
              break;
            }
          }
        } catch (e) {
          // Tainted or unreadable canvas shouldn't fail silently unless everything is blank.
        }
      } else {
        // WebGL canvas (e.g. Three.js) has no 2D context; presence with non-zero size counts.
        hasDrawnVisual = true;
      }
    }
  }

  for (const svg of svgs) {
    const rect = svg.getBoundingClientRect();
    if (rect.width >= 40 && rect.height >= 40) {
      hasVisibleVisual = true;
      if (svg.querySelector('path, circle, rect, line, polygon, polyline, text')) {
        hasDrawnVisual = true;
      }
    }
  }

  const hasInvalidNumbers = /\b(NaN|Infinity|undefined)\b/.test(bodyText);

  return {
    missingGlobals,
    hasRawDoubleDollar,
    hasRawInlineDollarLatex,
    hasInvalidNumbers,
    katexNodes,
    katexErrors,
    canvasCount: canvases.length,
    svgCount: svgs.length,
    collapsedCanvases,
    hasVisibleVisual,
    hasDrawnVisual,
  };
}"""

_INTERACTION_CHECK_JS = r"""() => {
  const sliders = Array.from(document.querySelectorAll('input[type="range"]')).slice(0, 2);
  for (const sl of sliders) {
    const min = parseFloat(sl.min || '0');
    const max = parseFloat(sl.max || '1');
    const mid = (min + max) / 2;
    sl.value = String(mid);
    sl.dispatchEvent(new Event('input', { bubbles: true }));
    sl.dispatchEvent(new Event('change', { bubbles: true }));
  }
  const btn = document.querySelector('button');
  if (btn) btn.click();
  const bodyText = document.body ? (document.body.innerText || '') : '';
  return /\b(NaN|Infinity|undefined)\b/.test(bodyText);
}"""


def _launch_browser(playwright_obj):
    """Launch headless Chromium, falling back to system Chrome/Edge if needed."""
    try:
        return playwright_obj.chromium.launch(headless=True)
    except Exception:
        for channel in ("chrome", "msedge"):
            try:
                return playwright_obj.chromium.launch(headless=True, channel=channel)
            except Exception:
                continue
        raise


def _format_page_error(err: Exception) -> str:
    """Include concise JS stack trace frames so Stage 2 repair knows which function threw."""
    stack = getattr(err, "stack", None)
    if stack:
        lines = [line.strip() for line in str(stack).splitlines()[:3] if line.strip()]
        if lines:
            return " | ".join(lines)
    return str(err)


def _run_playwright_checks(html: str, declared_libraries: list[str], wait_ms: int) -> ValidationResult:
    from playwright.sync_api import sync_playwright

    expected_globals = [
        LIBRARY_CATALOG[name].global_name
        for name in declared_libraries
        if name in LIBRARY_CATALOG
    ]

    page_errors: list[str] = []
    console_errors: list[str] = []

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.on("pageerror", lambda err: page_errors.append(_format_page_error(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )

            page.set_content(html, wait_until="load", timeout=20000)
            page.wait_for_timeout(wait_ms)

            dom = page.evaluate(_DOM_CHECK_JS, expected_globals)
            interaction_has_nan = page.evaluate(_INTERACTION_CHECK_JS)
            page.wait_for_timeout(150)
        finally:
            browser.close()

    errors: list[str] = []
    for err in dict.fromkeys(page_errors):
        errors.append(f"Uncaught pageerror: {err}")
    for err in dict.fromkeys(console_errors):
        errors.append(f"console.error: {err}")

    missing_globals: list[str] = dom["missingGlobals"]
    if missing_globals:
        errors.append(f"Declared library globals missing: {', '.join(missing_globals)}")

    if dom["hasInvalidNumbers"] or interaction_has_nan:
        errors.append("Simulation displayed 'NaN', 'Infinity', or 'undefined' in page text.")

    if "katex" in declared_libraries:
        if dom["hasRawDoubleDollar"]:
            errors.append("KaTeX did not render all math: raw '$$' found in page text.")
        if dom.get("hasRawInlineDollarLatex"):
            errors.append(
                "Raw inline '$...$' LaTeX leaked into visible UI text (e.g. '$m$' or '$\\lambda$'). "
                "Replace every '$symbol$' in labels, HUD, headers, and chart titles with plain text/Unicode like '(m)' or '(λ)'."
            )
        if dom["katexErrors"] > 0:
            errors.append(f"KaTeX reported {dom['katexErrors']} formula syntax error(s).")
        if dom["katexNodes"] == 0:
            errors.append("KaTeX was declared but no rendered .katex elements were found in DOM.")

    if dom.get("collapsedCanvases"):
        errors.append(
            "Visible simulation canvas collapsed to zero/tiny size: "
            f"{', '.join(dom['collapsedCanvases'])}. Ensure its container has CSS `flex-shrink: 0; min-height: 460px;`."
        )

    if not dom["hasVisibleVisual"]:
        errors.append("No visible simulation canvas or SVG (>= 40x40 px) found.")
    elif not dom["hasDrawnVisual"]:
        errors.append("Simulation canvas/chart appears blank (no drawn pixels or SVG shapes).")

    return ValidationResult(
        ok=len(errors) == 0,
        errors=errors,
        page_errors=page_errors,
        console_errors=console_errors,
        missing_globals=missing_globals,
    )


class PlaywrightValidator:
    """Runs generated HTML in headless Chromium and verifies runtime health."""

    def __init__(self, wait_ms: int = 500) -> None:
        self.wait_ms = wait_ms

    def validate(self, html: str, declared_libraries: list[str]) -> ValidationResult:
        """Execute Playwright validation safely even if called from an asyncio thread."""
        import asyncio

        try:
            asyncio.get_running_loop()
            in_loop = True
        except RuntimeError:
            in_loop = False

        if in_loop:
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(_run_playwright_checks, html, declared_libraries, self.wait_ms).result()
        return _run_playwright_checks(html, declared_libraries, self.wait_ms)

