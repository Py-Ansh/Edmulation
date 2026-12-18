"""Headless Playwright validator for generated simulation HTML pages."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess
import tempfile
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
  if (expectedGlobals.includes('THREE') && window.THREE) {
    if (typeof window.THREE.OrbitControls === 'undefined') {
      missingGlobals.push('THREE.OrbitControls');
    }
    if (typeof window.THREE.RoomEnvironment === 'undefined') {
      missingGlobals.push('THREE.RoomEnvironment');
    }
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
  let main2dIssue = null;
  const collapsedCanvases = [];

  const stage2dCanvas = document.querySelector('#view-2d') || document.querySelector('.viewport-stage canvas');
  if (!expectedGlobals.includes('THREE') && stage2dCanvas) {
    const sr = stage2dCanvas.getBoundingClientRect();
    if (!isVisibleInLayout(stage2dCanvas) || sr.width < 200 || sr.height < 200) {
      main2dIssue = `2D simulation canvas is too small or hidden (${Math.round(sr.width)}x${Math.round(sr.height)}px; expected >= 200x200).`;
    } else {
      const sctx = stage2dCanvas.getContext('2d');
      if (sctx && stage2dCanvas.width > 0 && stage2dCanvas.height > 0) {
        try {
          const sdata = sctx.getImageData(0, 0, stage2dCanvas.width, stage2dCanvas.height).data;
          const sr0 = sdata[0], sg0 = sdata[1], sb0 = sdata[2], sa0 = sdata[3];
          const stotal = Math.floor(sdata.length / 4);
          const sstep = Math.max(1, Math.floor(stotal / 4000));
          let sdrawn = false;
          for (let p = 0; p < stotal; p += sstep) {
            const idx = p * 4;
            if (
              Math.abs(sdata[idx] - sr0) > 4 ||
              Math.abs(sdata[idx + 1] - sg0) > 4 ||
              Math.abs(sdata[idx + 2] - sb0) > 4 ||
              Math.abs(sdata[idx + 3] - sa0) > 4
            ) {
              sdrawn = true;
              break;
            }
          }
          if (!sdrawn) {
            main2dIssue = '2D simulation canvas (#view-2d) is blank (uniform pixels). Ensure render2D() draws on load.';
          }
        } catch (e) {}
      }
    }
  }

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
        const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
        if (gl) {
          const attrs = gl.getContextAttributes ? gl.getContextAttributes() : null;
          if (attrs && attrs.preserveDrawingBuffer) {
            try {
              const sw = Math.min(canvas.width, 128);
              const sh = Math.min(canvas.height, 128);
              const ox = Math.max(0, Math.floor((canvas.width - sw) / 2));
              const oy = Math.max(0, Math.floor((canvas.height - sh) / 2));
              const buf = new Uint8Array(sw * sh * 4);
              gl.readPixels(ox, oy, sw, sh, gl.RGBA, gl.UNSIGNED_BYTE, buf);
              const r0 = buf[0], g0 = buf[1], b0 = buf[2];
              for (let p = 0; p < sw * sh; p += 16) {
                const i = p * 4;
                if (
                  Math.abs(buf[i] - r0) > 6 ||
                  Math.abs(buf[i + 1] - g0) > 6 ||
                  Math.abs(buf[i + 2] - b0) > 6
                ) {
                  hasDrawnVisual = true;
                  break;
                }
              }
            } catch (e) {
              hasDrawnVisual = true;
            }
          } else {
            hasDrawnVisual = true;
          }
        } else {
          hasDrawnVisual = true;
        }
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

  const chartIssues = [];
  if (window.Chart && window.Chart.instances) {
    const charts = Object.values(window.Chart.instances);
    if (charts.length >= 2) {
      for (const ch of charts) {
        const xType = ch && ch.options && ch.options.scales && ch.options.scales.x && ch.options.scales.x.type;
        if (xType === 'category') {
          chartIssues.push('Chart uses category x-axis instead of linear {x, y} numeric scatter/line.');
        }
        if (ch && ch.canvas) {
          const cr = ch.canvas.getBoundingClientRect();
          if (isVisibleInLayout(ch.canvas) && (cr.width < 160 || cr.height < 110)) {
            chartIssues.push(`Chart canvas too small (${Math.round(cr.width)}x${Math.round(cr.height)}px).`);
          }
        }
      }
    }
  }

  const hasHorizontalOverflow = document.documentElement.scrollWidth - window.innerWidth > 32;
  const hasInvalidNumbers = /\b(NaN|Infinity|undefined)\b/.test(bodyText);

  return {
    missingGlobals,
    hasRawDoubleDollar,
    hasRawInlineDollarLatex,
    hasInvalidNumbers,
    hasHorizontalOverflow,
    chartIssues: Array.from(new Set(chartIssues)),
    katexNodes,
    katexErrors,
    canvasCount: canvases.length,
    svgCount: svgs.length,
    collapsedCanvases,
    hasVisibleVisual,
    hasDrawnVisual,
    main2dIssue,
  };
}"""

_INTERACTION_CHECK_JS = r"""async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const sliders = Array.from(document.querySelectorAll('input[type="range"]')).slice(0, 2);
  for (const sl of sliders) {
    const min = parseFloat(sl.min || '0');
    const max = parseFloat(sl.max || '1');
    const mid = (min + max) / 2;
    sl.value = String(mid);
    sl.dispatchEvent(new Event('input', { bubbles: true }));
    sl.dispatchEvent(new Event('change', { bubbles: true }));
  }

  const presetSel = document.querySelector('select');
  if (presetSel && presetSel.options && presetSel.options.length > 1) {
    presetSel.selectedIndex = 1;
    presetSel.dispatchEvent(new Event('change', { bubbles: true }));
    await sleep(120);
  }

  const btn = document.querySelector('button');
  if (btn) btn.click();

  let toggleFailed2D = false;
  const buttons = Array.from(document.querySelectorAll('button'));
  const hasView3dBtn = buttons.some((b) => /\b3D\b/i.test(b.textContent || ''));
  const view2dBtn = hasView3dBtn
    ? buttons.find((b) => /\b2D\b/i.test(b.textContent || ''))
    : null;
  if (view2dBtn) {
    view2dBtn.click();
    await sleep(220);
    const has2DVisible = Array.from(document.querySelectorAll('canvas')).some((c) => {
      const r = c.getBoundingClientRect();
      return r.width >= 200 && r.height >= 150 && getComputedStyle(c).display !== 'none';
    });
    if (!has2DVisible) {
      toggleFailed2D = true;
    }
    const view3dBtn = Array.from(document.querySelectorAll('button')).find((b) =>
      /\b3D\b/i.test(b.textContent || '')
    );
    if (view3dBtn) view3dBtn.click();
    await sleep(120);
  }

  const bodyText = document.body ? (document.body.innerText || '') : '';
  return {
    hasInvalidNumbers: /\b(NaN|Infinity|undefined)\b/.test(bodyText),
    toggleFailed2D,
  };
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


_INLINE_SCRIPT_RE = re.compile(
    r"<script(?![^>]*\bsrc\s*=)(?![^>]*\bid\s*=\s*[\"']sim-helpers[\"'])(?![^>]*\btype\s*=\s*[\"'](?:importmap|module)[\"'])[^>]*>([\s\S]*?)</script\s*>",
    flags=re.IGNORECASE,
)


def _extract_code_context(code: str, line_no: int, radius: int = 4) -> str:
    """Return a +/-4 line excerpt around a failing JS line for exact Stage 2 repair."""
    lines = code.splitlines()
    if not lines:
        return ""
    start = max(1, line_no - radius)
    end = min(len(lines), line_no + radius)
    return "\n".join(
        f"{'>>>' if idx == line_no else '   '} {idx:4d} | {lines[idx - 1]}"
        for idx in range(start, end + 1)
    )


def _run_static_checks(html: str, declared_libraries: list[str]) -> list[str]:
    """Run fast Node syntax check and static CSP checks before launching Playwright."""
    errors: list[str] = []
    for idx, match in enumerate(_INLINE_SCRIPT_RE.finditer(html), start=1):
        js_code = match.group(1)
        if not js_code.strip():
            continue
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
                tmp.write(js_code)
                tmp_path = Path(tmp.name)
            proc = subprocess.run(
                ["node", "--check", str(tmp_path)],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode != 0:
                stderr = (proc.stderr or "").strip()
                m_line = re.search(r":(\d+)\s*\n", stderr)
                line_ctx = (
                    "\n" + _extract_code_context(js_code, int(m_line.group(1)))
                    if m_line
                    else ""
                )
                errors.append(f"JS SyntaxError in inline <script #{idx}>: {stderr[:320]}{line_ctx}")
        except FileNotFoundError:
            pass
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

        if "threejs" in declared_libraries and "FontLoader" in js_code:
            errors.append(
                "Three.js `FontLoader` is blocked by offline CSP. Use `CanvasTexture` on `THREE.Sprite` instead."
            )
    return errors


def _run_playwright_checks(html: str, declared_libraries: list[str], wait_ms: int) -> ValidationResult:
    static_errors = _run_static_checks(html, declared_libraries)
    if static_errors:
        return ValidationResult(ok=False, errors=static_errors)

    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

    expected_globals = [
        LIBRARY_CATALOG[name].global_name
        for name in declared_libraries
        if name in LIBRARY_CATALOG and LIBRARY_CATALOG[name].global_name
    ]

    page_errors: list[str] = []
    console_errors: list[str] = []
    request_failures: list[str] = []
    timeout_error: str | None = None

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(40000)
            page.on("pageerror", lambda err: page_errors.append(_format_page_error(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )
            page.on(
                "requestfailed",
                lambda req: request_failures.append(req.url)
                if not req.url.startswith(("data:", "blob:"))
                else None,
            )

            try:
                page.set_content(html, wait_until="load", timeout=40000)
                page.wait_for_timeout(wait_ms)

                dom = page.evaluate(_DOM_CHECK_JS, expected_globals)
                interaction = page.evaluate(_INTERACTION_CHECK_JS)
                page.set_viewport_size({"width": 1024, "height": 768})
                page.wait_for_timeout(120)
                page.set_viewport_size({"width": 1280, "height": 800})
                page.wait_for_timeout(120)
            except PlaywrightTimeoutError as exc:
                timeout_error = (
                    f"Playwright page load/execution timed out after 40s ({exc}). "
                    "Avoid blocking loops or heavy startup work during page load."
                )
        finally:
            browser.close()

    if timeout_error is not None:
        timed_out_errors = [timeout_error]
        for err in dict.fromkeys(page_errors):
            timed_out_errors.append(f"Uncaught pageerror: {err}")
        for err in dict.fromkeys(console_errors):
            timed_out_errors.append(f"console.error: {err}")
        for url in dict.fromkeys(request_failures):
            timed_out_errors.append(f"Network/CSP requestfailed: {url}")
        return ValidationResult(
            ok=False,
            errors=timed_out_errors,
            page_errors=page_errors,
            console_errors=console_errors,
        )

    errors: list[str] = []
    for err in dict.fromkeys(page_errors):
        errors.append(f"Uncaught pageerror: {err}")
    for err in dict.fromkeys(console_errors):
        errors.append(f"console.error: {err}")
    for url in dict.fromkeys(request_failures):
        errors.append(f"Network/CSP requestfailed: {url}")

    missing_globals: list[str] = dom["missingGlobals"]
    if missing_globals:
        errors.append(f"Declared library globals missing: {', '.join(missing_globals)}")

    if dom["hasInvalidNumbers"] or interaction.get("hasInvalidNumbers"):
        errors.append("Simulation displayed 'NaN', 'Infinity', or 'undefined' in page text.")

    if interaction.get("toggleFailed2D"):
        errors.append(
            "Toggling 3D -> 2D view left the 2D canvas invisible or collapsed (< 200x150 px). "
            "Ensure `setViewMode()` calls `resizeActiveView()` and renders immediately."
        )

    for issue in dom.get("chartIssues") or []:
        errors.append(issue)

    if dom.get("hasHorizontalOverflow"):
        errors.append("Page has horizontal scroll overflow at 1280px desktop width.")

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

    if dom.get("main2dIssue"):
        errors.append(dom["main2dIssue"])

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

