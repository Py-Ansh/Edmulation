"""Pinned JS/CSS library catalog, prompt renderer, and HTML CSP/tag injector."""

from dataclasses import dataclass
from html import escape
from pathlib import Path
import re
from urllib.parse import urlparse


@dataclass(frozen=True)
class AssetRef:
    """A single pinned CDN script or stylesheet asset with SRI hash."""

    url: str
    sri: str


@dataclass(frozen=True)
class LibrarySpec:
    """Catalog entry describing an allowed front-end library."""

    name: str
    global_name: str
    version: str
    when_to_use: str
    scripts: tuple[AssetRef, ...]
    styles: tuple[AssetRef, ...]
    usage_snippet: str


LIBRARY_CATALOG: dict[str, LibrarySpec] = {
    "chartjs": LibrarySpec(
        name="chartjs",
        global_name="Chart",
        version="4.4.7",
        when_to_use="2D time-series, phase-space, or bar/scatter plots that update live.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js",
                sri="sha384-vsrfeLOOY6KuIYKDlmVH5UiBmgIdB1oEf7p01YgWHuqmOHfZr374+odEv96n9tNC",
            ),
        ),
        styles=(),
        usage_snippet=(
            "const chart = new Chart(ctx, {\n"
            "  type: 'line',\n"
            "  data: { labels: [], datasets: [{ label: 'y(t)', data: [], borderColor: '#2563eb', pointRadius: 0 }] },\n"
            "  options: { animation: false, responsive: true, scales: { x: { title: { display: true, text: 't (s)' } } } }\n"
            "});\n"
            "// Update: chart.data.labels.push(t.toFixed(2)); chart.data.datasets[0].data.push(y); chart.update('none');"
        ),
    ),
    "matterjs": LibrarySpec(
        name="matterjs",
        global_name="Matter",
        version="0.20.0",
        when_to_use="2D rigid-body collisions, pulleys, springs, stacked blocks, or inclined planes.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/matter-js@0.20.0/build/matter.min.js",
                sri="sha384-ZRKYEXtLBVeqs9z1WxyeKutCqnkqolS/r1EUWuoUpG4ZKbnRAIXnHhHdnNuiB6CL",
            ),
        ),
        styles=(),
        usage_snippet=(
            "const { Engine, Render, World, Bodies } = Matter;\n"
            "const engine = Engine.create();\n"
            "const render = Render.create({ element: container, engine, options: { width: 600, height: 360, wireframes: false } });\n"
            "World.add(engine.world, [Bodies.rectangle(300, 350, 600, 20, { isStatic: true })]);\n"
            "Render.run(render); // Step manually with Engine.update(engine, dt * 1000) in your loop."
        ),
    ),
    "katex": LibrarySpec(
        name="katex",
        global_name="katex",
        version="0.16.11",
        when_to_use="Rendering LaTeX equations cleanly (always include when displaying equations).",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js",
                sri="sha384-7zkQWkzuo3B5mTepMUcHkMB5jZaolc2xDwL6VFqjFALcbeS9Ggm/Yr2r3Dy4lfFg",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js",
                sri="sha384-43gviWU0YVjaDtb/GhzOouOXtZMP/7XUzwPTstBeZFe/+rCMvRwr4yROQP43s0Xk",
            ),
        ),
        styles=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css",
                sri="sha384-nB0miv6/jRmo5UMMR1wu3Gz6NLsoTkbqJghGIsx//Rlm+ZU03BU6SQNC66uf4l5+",
            ),
        ),
        usage_snippet=(
            "// Option A (auto-render container): renderMathInElement(document.getElementById('equations'), {\n"
            "//   delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}]\n"
            "// });\n"
            "// Option B (direct): katex.render(latexStr, elem, { displayMode: true, throwOnError: false });"
        ),
    ),
    "threejs": LibrarySpec(
        name="threejs",
        global_name="THREE",
        version="r128",
        when_to_use="3D simulations, outdoor physics environments, orbital mechanics, 3D molecules, or vector fields (includes THREE.OrbitControls).",
        scripts=(
            AssetRef(
                url="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js",
                sri="sha384-CI3ELBVUz9XQO+97x6nwMDPosPR5XvsxW2ua7N1Xeygeh1IxtgqtCkGfQY9WWdHu",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js",
                sri="sha384-wagZhIFgY4hD+7awjQjR4e2E294y6J2HSnd8eTNc15ZubTeQeVRZwhQJ+W6hnBsf",
            ),
        ),
        styles=(),
        usage_snippet=(
            "const scene = new THREE.Scene();\n"
            "const camera = new THREE.PerspectiveCamera(60, w / h, 0.1, 1000);\n"
            "const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });\n"
            "renderer.setSize(w, h); container.appendChild(renderer.domElement);\n"
            "const controls = new THREE.OrbitControls(camera, renderer.domElement);\n"
            "camera.position.set(0, 5, 12); controls.update(); renderer.render(scene, camera);"
        ),
    ),
    "mathjs": LibrarySpec(
        name="mathjs",
        global_name="math",
        version="13.2.3",
        when_to_use="Complex numbers, matrices, symbolic/parsed user expressions, or linear algebra.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/mathjs@13.2.3/lib/browser/math.min.js",
                sri="sha384-6GRVTI22rVWRJTelFD2OwAnwdWj8AIzyzep/QDioKop845B9rWuw9l+VhcZjj20u",
            ),
        ),
        styles=(),
        usage_snippet=(
            "const compiled = math.compile('a * sin(w * t)');\n"
            "const val = compiled.evaluate({ a: 2, w: 3.14, t: 0.5 });"
        ),
    ),
    "p5js": LibrarySpec(
        name="p5js",
        global_name="p5",
        version="1.11.2",
        when_to_use="Creative 2D particle sketches, cellular automata, or wave interference visuals.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/p5@1.11.2/lib/p5.min.js",
                sri="sha384-fN6ZTti0XTr3VpiB6wpl+XOK8SAd8oa3WaMuDrOIQh7x1KuAXYjsp8nQag3IQ5xR",
            ),
        ),
        styles=(),
        usage_snippet=(
            "new p5((p) => {\n"
            "  p.setup = () => { p.createCanvas(600, 360); };\n"
            "  p.draw = () => { p.background(248); p.circle(p.width / 2, p.height / 2, 40); };\n"
            "}, container);"
        ),
    ),
    "d3": LibrarySpec(
        name="d3",
        global_name="d3",
        version="7.9.0",
        when_to_use="Custom SVG diagrams, heatmaps, vector fields, or interactive geometric plots.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js",
                sri="sha384-CjloA8y00+1SDAUkjs099PVfnY2KmDC2BZnws9kh8D/lX1s46w6EPhpXdqMfjK6i",
            ),
        ),
        styles=(),
        usage_snippet=(
            "const svg = d3.select(container).append('svg').attr('viewBox', '0 0 600 300');\n"
            "const x = d3.scaleLinear().domain([0, 10]).range([40, 580]);"
        ),
    ),
    "plotly": LibrarySpec(
        name="plotly",
        global_name="Plotly",
        version="2.35.3",
        when_to_use="3D surface plots, contour plots, or multi-panel scientific charts.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.3/plotly.min.js",
                sri="sha384-MqL7Cy3itNqCI1Wlc926K0XhyRKJ/NMqTaytIIEB+QIdInOploxqRIHRKLlhPykM",
            ),
        ),
        styles=(),
        usage_snippet=(
            "Plotly.newPlot(div, [{ x: [0, 1, 2], y: [0, 1, 4], type: 'scatter', mode: 'lines' }],\n"
            "  { margin: { t: 25, r: 15, b: 40, l: 45 }, xaxis: { title: 'x' }, yaxis: { title: 'y' } });"
        ),
    ),
}

_EXTERNAL_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\bsrc\s*=[^>]*>[\s\S]*?</script\s*>",
    flags=re.IGNORECASE,
)
_EXTERNAL_LINK_RE = re.compile(
    r"<link\b[^>]*\bhref\s*=[^>]*>",
    flags=re.IGNORECASE,
)
_EXISTING_CSP_RE = re.compile(
    r"<meta\b[^>]*http-equiv\s*=\s*[\"']?Content-Security-Policy[\"']?[^>]*>",
    flags=re.IGNORECASE,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def load_sim_helpers_js() -> str:
    """Read the inline helper library from LLM/static/sim-helpers.js."""
    return (STATIC_DIR / "sim-helpers.js").read_text(encoding="utf-8")


def filter_known_libraries(names: list[str]) -> list[str]:
    """Deduplicate and keep only library names registered in LIBRARY_CATALOG."""
    seen: set[str] = set()
    kept: list[str] = []
    for raw in names:
        key = raw.strip().lower()
        if key in LIBRARY_CATALOG and key not in seen:
            seen.add(key)
            kept.append(key)
    return kept


def render_catalog_prompt(selected: list[str] | None = None) -> str:
    """Format the library catalog as text for Stage 2 (full snippets for `selected` or all if None)."""
    lines = [
        "Available libraries (declare by name in the JSON `libraries` array; do NOT write <script src> or <link> tags):"
    ]
    selected_set = set(selected) if selected is not None else None
    for spec in LIBRARY_CATALOG.values():
        if selected_set is None or spec.name in selected_set:
            lines.append(
                f"- {spec.name} (v{spec.version}, global `{spec.global_name}`): {spec.when_to_use}\n"
                f"  Usage:\n  ```js\n  {spec.usage_snippet.replace(chr(10), chr(10) + '  ')}\n  ```"
            )
        else:
            lines.append(f"- {spec.name} (v{spec.version}, global `{spec.global_name}`): {spec.when_to_use}")
    return "\n".join(lines)


def _allowed_hosts(libraries: list[str]) -> list[str]:
    hosts: set[str] = set()
    for name in libraries:
        spec = LIBRARY_CATALOG[name]
        for asset in (*spec.scripts, *spec.styles):
            parsed = urlparse(asset.url)
            if parsed.scheme and parsed.netloc:
                hosts.add(f"{parsed.scheme}://{parsed.netloc}")
    return sorted(hosts)


def build_csp_meta(libraries: list[str]) -> str:
    """Build a strict Content-Security-Policy <meta> tag for the chosen libraries."""
    hosts = _allowed_hosts(libraries)
    host_list = " ".join(hosts)
    script_src = f"'unsafe-inline' {host_list}".strip()
    style_src = f"'unsafe-inline' {host_list}".strip()
    font_src = host_list if host_list else "'none'"

    policy = (
        "default-src 'none'; "
        f"script-src {script_src}; "
        f"style-src {style_src}; "
        f"font-src {font_src}; "
        "img-src data: blob:; "
        "connect-src 'none'; "
        "form-action 'none'; "
        "frame-src 'none'; "
        "object-src 'none'; "
        "base-uri 'none';"
    )
    # CSP attribute uses double quotes; keep single quotes literal for readability.
    safe_policy = policy.replace("&", "&amp;").replace('"', "&quot;")
    return f'<meta http-equiv="Content-Security-Policy" content="{safe_policy}">'


def build_library_tags(libraries: list[str]) -> str:
    """Generate pinned <link> and <script> tags with SRI for the chosen libraries."""
    tags: list[str] = []
    for name in libraries:
        spec = LIBRARY_CATALOG[name]
        for style in spec.styles:
            tags.append(
                f'<link rel="stylesheet" href="{escape(style.url, quote=True)}" '
                f'integrity="{escape(style.sri, quote=True)}" crossorigin="anonymous">'
            )
        for script in spec.scripts:
            tags.append(
                f'<script src="{escape(script.url, quote=True)}" '
                f'integrity="{escape(script.sri, quote=True)}" crossorigin="anonymous"></script>'
            )
    return "\n  ".join(tags)


def strip_external_tags(html: str) -> str:
    """Remove any external <script src>, <link href>, or old CSP meta tags written by the LLM."""
    cleaned = _EXTERNAL_SCRIPT_RE.sub("", html)
    cleaned = _EXTERNAL_LINK_RE.sub("", cleaned)
    cleaned = _EXISTING_CSP_RE.sub("", cleaned)
    return cleaned


def _ensure_html_shell(html: str) -> str:
    """Ensure the document has <html> and <head> tags so head injection always succeeds."""
    trimmed = html.strip()
    if "<html" not in trimmed.lower():
        return f"<!DOCTYPE html>\n<html lang=\"en\">\n<head></head>\n<body>\n{trimmed}\n</body>\n</html>"
    if "<head" not in trimmed.lower():
        return re.sub(
            r"(<html\b[^>]*>)",
            r"\1\n<head></head>",
            trimmed,
            count=1,
            flags=re.IGNORECASE,
        )
    return trimmed


def inject_security_and_libraries(raw_html: str, declared_libraries: list[str]) -> tuple[str, list[str]]:
    """Strip unapproved tags and inject CSP, pinned library tags, and inline sim-helpers.js."""
    chosen = filter_known_libraries(declared_libraries)
    cleaned = _ensure_html_shell(strip_external_tags(raw_html))

    csp_tag = build_csp_meta(chosen)
    lib_tags = build_library_tags(chosen)
    helpers_js = load_sim_helpers_js().replace("</script>", "<\\/script>")
    helpers_tag = f"<script id=\"sim-helpers\">\n{helpers_js}\n</script>"

    head_block_parts = [csp_tag]
    if lib_tags:
        head_block_parts.append(lib_tags)
    head_block_parts.append(helpers_tag)
    injection = "\n  " + "\n  ".join(head_block_parts) + "\n"

    # Inject right after <head...> so CSP and library globals load before any inline simulation code.
    final_html = re.sub(
        r"(<head\b[^>]*>)",
        lambda match: match.group(1) + injection,
        cleaned,
        count=1,
        flags=re.IGNORECASE,
    )
    return final_html, chosen
