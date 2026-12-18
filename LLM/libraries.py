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


THREE_VERSION = "0.187.0"

LIBRARY_CATALOG: dict[str, LibrarySpec] = {
    "chartjs": LibrarySpec(
        name="chartjs",
        global_name="Chart",
        version="4.6.3",
        when_to_use="2D time-series, phase-space, or scatter/line plots with true numeric linear axes.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/chart.js@4.6.3/dist/chart.umd.min.js",
                sri="sha384-15+MaZPOQzB6LgzespevqKOM2SRE6r5627BhWsFOtm0OQQS0adbw35Gsmt3mxPVE",
            ),
        ),
        styles=(),
        usage_snippet=(
            "// ALWAYS wrap each chart <canvas> in <div class='chart-wrap' style='position:relative;height:240px;'>.\n"
            "// ALWAYS use {x, y} numeric objects with scales.x.type = 'linear' (NEVER push to data.labels).\n"
            "const chart = new Chart(ctx, {\n"
            "  type: 'scatter',\n"
            "  data: { datasets: [{ label: 'y(t)', data: [], showLine: true, borderColor: '#38bdf8', borderWidth: 2, pointRadius: 0, tension: 0 }] },\n"
            "  options: {\n"
            "    animation: false, responsive: true, maintainAspectRatio: false,\n"
            "    scales: {\n"
            "      x: { type: 'linear', title: { display: true, text: 'Time (s)', color: '#9ca3af' }, ticks: { color: '#9ca3af' }, grid: { color: 'rgba(255,255,255,0.07)' } },\n"
            "      y: { type: 'linear', title: { display: true, text: 'Position (m)', color: '#9ca3af' }, ticks: { color: '#9ca3af' }, grid: { color: 'rgba(255,255,255,0.07)' } }\n"
            "    }\n"
            "  }\n"
            "});\n"
            "// Update in place: chart.data.datasets[0].data.push({ x: t, y: val }); chart.update('none');"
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
        version="0.19.1",
        when_to_use="Rendering LaTeX math and chemistry equations (includes mhchem \\ce{...}).",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.js",
                sri="sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/contrib/auto-render.min.js",
                sri="sha384-bjyGPfbij8/NDKJhSGZNP/khQVgtHUE5exjm4Ydllo42FwIgYsdLO2lXGmRBf5Mz",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/contrib/mhchem.min.js",
                sri="sha384-fB8BH//9nBzROkMUsu/Dr35jWHIbnKesUo9rW0hfEgw8mZGnkAyBAjKX9F98OVuo",
            ),
        ),
        styles=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.css",
                sri="sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG",
            ),
        ),
        usage_snippet=(
            "// ALWAYS use String.raw`...` so \\frac, \\theta, \\nu, \\rho, \\upsilon never cause JS SyntaxError.\n"
            "// Chemistry equations can use \\ce{...} (mhchem is preloaded).\n"
            "katex.render(String.raw`F = -k x - c \\dot{x}`, elem, { displayMode: true, throwOnError: false });"
        ),
    ),
    "threejs": LibrarySpec(
        name="threejs",
        global_name="THREE",
        version=THREE_VERSION,
        when_to_use="Studio-grade 3D scenes & lab apparatus (r187 with OrbitControls + RoomEnvironment IBL).",
        scripts=(
            AssetRef(
                url=f"https://cdn.jsdelivr.net/npm/three@{THREE_VERSION}/build/three.module.min.js",
                sri="sha384-9bdc/m98xZLhaPIxVG2gNC2aYWzhRmURsrQYkzArHqsLSVeeqWmrumq2FsPRnJEB",
            ),
            AssetRef(
                url=f"https://cdn.jsdelivr.net/npm/three@{THREE_VERSION}/examples/jsm/controls/OrbitControls.js",
                sri="sha384-ZVBN/wmVxgX0mUGjFJXakzzdZrAF4g4aHfKyusbjoF0WsVXSoGpeM/qRaVnXtaFo",
            ),
            AssetRef(
                url=f"https://cdn.jsdelivr.net/npm/three@{THREE_VERSION}/examples/jsm/environments/RoomEnvironment.js",
                sri="sha384-/H49oz0ZtMgJNgMZ+OhhuMuKBOsaiC3kY0/PZSvgJJXAOJJwmSBJjzlV5lJul3MB",
            ),
        ),
        styles=(),
        usage_snippet=(
            "// Three.js r187 studio setup (THREE, THREE.OrbitControls, THREE.RoomEnvironment preload before DOMContentLoaded):\n"
            "const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });\n"
            "renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));\n"
            "renderer.outputColorSpace = THREE.SRGBColorSpace;\n"
            "renderer.toneMapping = THREE.ACESFilmicToneMapping;\n"
            "renderer.toneMappingExposure = 1.1;\n"
            "renderer.shadowMap.enabled = true;\n"
            "renderer.shadowMap.type = THREE.PCFSoftShadowMap;\n"
            "renderer.setSize(w, h); container.appendChild(renderer.domElement);\n"
            "const pmrem = new THREE.PMREMGenerator(renderer);\n"
            "scene.environment = pmrem.fromScene(new THREE.RoomEnvironment(), 0.04).texture;\n"
            "pmrem.dispose();\n"
            "const controls = new THREE.OrbitControls(camera, renderer.domElement);\n"
            "controls.enableDamping = true; controls.dampingFactor = 0.06;"
        ),
    ),
    "mathjs": LibrarySpec(
        name="mathjs",
        global_name="math",
        version="15.3.0",
        when_to_use="Complex numbers, matrices, symbolic/parsed user expressions, or linear algebra.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/mathjs@15.3.0/lib/browser/math.min.js",
                sri="sha384-HXdP0NV8xHvW97s+X1iu7orJCPHvFoVIo4285FLv6b/gURDpylfiAZz+un4HeF+h",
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
        version="2.4.0",
        when_to_use="Creative 2D particle sketches, cellular automata, or wave interference visuals.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/p5@2.4.0/lib/p5.min.js",
                sri="sha384-rcP1CPdkMPs3RfZNrF0DgxdaFM1t5rcIw5CmGbe+Y/2EVHpXRuKoaRqnjQfkg8/a",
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
        version="7.9.2",
        when_to_use="Custom SVG diagrams, heatmaps, vector fields, or interactive geometric plots.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/d3@7.9.2/dist/d3.min.js",
                sri="sha384-LxfWGZyh6PaLjBRPf7NWiEYs9Mn0UQ6ZmqbLLZhxlOBBNWF2a2K0Pfc5efkrNnhQ",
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
        version="4.1.1",
        when_to_use="3D surface plots, contour plots, or multi-panel scientific charts.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@4.1.1/plotly.min.js",
                sri="sha384-AFNp2MtSm5/oZbEs/J19F/Ah57MEiVsoed8nE3fq2Wnccdl1u/EkyJ9XKKU8rt7+",
            ),
        ),
        styles=(),
        usage_snippet=(
            "Plotly.newPlot(div, [{ x: [0, 1, 2], y: [0, 1, 4], type: 'scatter', mode: 'lines' }],\n"
            "  { margin: { t: 25, r: 15, b: 40, l: 45 }, xaxis: { title: 'x' }, yaxis: { title: 'y' } });"
        ),
    ),
    "tailwindcss": LibrarySpec(
        name="tailwindcss",
        global_name="",
        version="4.3.5",
        when_to_use="Tailwind CSS v4 Browser CDN + Inter & JetBrains Mono fonts for polished spacing, cards, buttons, and typography.",
        scripts=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4.3.5/dist/index.global.js",
                sri="sha384-t+qLIxS5zM/KF99/doWY+dxTsavdvgayaZt8A9ntLsUjEkiXzYl5M3Ij8zVFPL9j",
            ),
        ),
        styles=(
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/@fontsource/inter@5.3.2/400.css",
                sri="sha384-MMt46wU4Awkp6fiNCUXSbW+0T79StZvN333bMQnVFzzWw3MmjWckZACAcaWFUtt/",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/@fontsource/inter@5.3.2/600.css",
                sri="sha384-fgpAe6k9tWx3YoUzpC4se7tH/poGcqjq2seuGvRJ/lUred4/aqDzOuJeVzk+6CB9",
            ),
            AssetRef(
                url="https://cdn.jsdelivr.net/npm/@fontsource/jetbrains-mono@5.3.1/500.css",
                sri="sha384-aoH1ewqr2JCQItENLgCNciLHT2EjCn2KaE2012ABmTlhnsApNP070lYTQoDR+vJG",
            ),
        ),
        usage_snippet=(
            "// Tailwind v4 Browser CDN + Inter (400, 600) & JetBrains Mono (500) are preloaded.\n"
            "// Add in <head>: <style type=\"text/tailwindcss\">@theme { --font-sans: 'Inter', system-ui, sans-serif; --font-mono: 'JetBrains Mono', ui-monospace, monospace; }</style>\n"
            "// NEVER write unlayered resets (* { margin: 0; padding: 0; }) or bare button/table rules in <style> — they override Tailwind v4 utilities.\n"
            "// Always toggle complete literal Tailwind class names in JS (never template-interpolated class names)."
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
_EXTERNAL_CSS_IMPORT_RE = re.compile(
    r"@import\s+(?:url\([^)]*\)|[\"'][^\"']*[\"'])\s*;?",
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
    """Format the preloaded library catalog as text for Stage 2."""
    lines = [
        "Preloaded global libraries (already injected by the server — do NOT write <script src> or <link href> tags):"
    ]
    selected_set = set(selected) if selected is not None else None
    for spec in LIBRARY_CATALOG.values():
        if selected_set is None or spec.name in selected_set:
            global_note = f", global `{spec.global_name}`" if spec.global_name else ""
            lines.append(
                f"- {spec.name} (v{spec.version}{global_note}): {spec.when_to_use}\n"
                f"  Usage:\n  ```js\n  {spec.usage_snippet.replace(chr(10), chr(10) + '  ')}\n  ```"
            )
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
    """Generate pinned <link>, <script>, and Three.js r187 importmap/module bridge tags with SRI."""
    tags: list[str] = []
    for name in libraries:
        spec = LIBRARY_CATALOG[name]
        if name == "threejs":
            v = spec.version
            integrity_entries = ",\n      ".join(
                f'"{asset.url}": "{asset.sri}"' for asset in spec.scripts if asset.sri
            )
            tags.append(
                '<script type="importmap">\n'
                '  {\n'
                '    "imports": {\n'
                f'      "three": "https://cdn.jsdelivr.net/npm/three@{v}/build/three.module.min.js",\n'
                f'      "three/addons/": "https://cdn.jsdelivr.net/npm/three@{v}/examples/jsm/"\n'
                '    },\n'
                '    "integrity": {\n'
                f'      {integrity_entries}\n'
                '    }\n'
                '  }\n'
                '  </script>\n'
                '  <script type="module">\n'
                '    import * as THREE_NS from "three";\n'
                '    import { OrbitControls } from "three/addons/controls/OrbitControls.js";\n'
                '    import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";\n'
                '    window.THREE = Object.assign({}, THREE_NS, { OrbitControls, RoomEnvironment });\n'
                '  </script>'
            )
            continue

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


_SIM_HELPERS_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\bid\s*=\s*[\"']sim-helpers[\"'][^>]*>[\s\S]*?</script\s*>",
    flags=re.IGNORECASE,
)
_IMPORTMAP_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\btype\s*=\s*[\"']importmap[\"'][^>]*>[\s\S]*?</script\s*>",
    flags=re.IGNORECASE,
)
_THREE_BRIDGE_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\btype\s*=\s*[\"']module[\"'][^>]*>[\s\S]*?window\.THREE\s*=[\s\S]*?</script\s*>",
    flags=re.IGNORECASE,
)


def strip_external_tags(html: str) -> str:
    """Remove any external <script src>, <link href>, CSS @import, or old CSP meta tags written by the LLM."""
    cleaned = _EXTERNAL_SCRIPT_RE.sub("", html)
    cleaned = _EXTERNAL_LINK_RE.sub("", cleaned)
    cleaned = _EXTERNAL_CSS_IMPORT_RE.sub("", cleaned)
    cleaned = _EXISTING_CSP_RE.sub("", cleaned)
    return cleaned


def strip_injected_shell(html: str) -> str:
    """Remove server-injected CSP, CDN tags, importmap bridge, and sim-helpers before edit prompts."""
    cleaned = strip_external_tags(html)
    cleaned = _SIM_HELPERS_SCRIPT_RE.sub("", cleaned)
    cleaned = _IMPORTMAP_SCRIPT_RE.sub("", cleaned)
    cleaned = _THREE_BRIDGE_SCRIPT_RE.sub("", cleaned)
    return cleaned.strip()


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
