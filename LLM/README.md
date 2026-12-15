# Edmulation LLM Simulation Pipeline

Standalone two-stage FastAPI service inside `LLM/` that turns a physics, chemistry, or mathematics topic into a self-contained, CSP-hardened interactive HTML5 Canvas simulation using **Google GenAI** (default: `gemini-3.5-flash-lite` with automatic fallback to `gemini-3.8-flash` and `gemini-3.6-flash`).

---

## Security Requirement for Consumers

> **IMPORTANT:** Any frontend or backend embedding the returned `html` string **MUST** render it inside a sandboxed `<iframe>` **without** `allow-same-origin`:
>
> ```html
> <iframe sandbox="allow-scripts" srcdoc="..."></iframe>
> ```
>
> Never add `allow-same-origin` alongside `allow-scripts` — doing so would let generated simulation JavaScript escape the sandbox and access the host origin. Each generated page also includes a strict `<meta http-equiv="Content-Security-Policy">` with `connect-src 'none'`, `form-action 'none'`, `frame-src 'none'`, and `object-src 'none'`.

---

## How the Two-Stage Pipeline Works

1. **Stage 1 — Research (`LLM/research/stage1.py`):**
   * Takes a topic string (plus optional DuckDuckGo + Wikipedia snippets when `ENABLE_WEB_SEARCH=true`).
   * Uses up to `MAX_CONTEXT_EXAMPLES` (default `3`) closest briefs from `LLM/examples/` via `retrieve_stage1_examples()`.
   * Generates a structured `KnowledgeBrief` JSON (`summary`, `core_theory`, LaTeX `equations` with SI units, interactive `parameters`, `derived_quantities`, `numerical_method`, `visualization`, and `recommended_libraries`), validated with Pydantic (1 automatic retry on schema error).
2. **Stage 2 — Build & Validate (`LLM/stage2.py`, `LLM/validator.py`):**
   * Feeds the `KnowledgeBrief` plus the **single closest** unescaped reference simulation (`retrieve_stage2_examples(..., k=1)`) to the model.
   * The model outputs **raw HTML only** (`<!DOCTYPE html>` to `</html>`, extracted via `extract_raw_html()`), while `title`, `explanation`, `equations`, and `libraries` are populated directly from the validated Stage 1 `KnowledgeBrief`.
   * `inject_security_and_libraries()` strips any unapproved external `<script src>` / `<link href>` tags and injects the strict CSP `<meta>`, pinned CDN assets (e.g., KaTeX with SRI hashes), and inline `LLM/static/sim-helpers.js`.
   * `PlaywrightValidator` runs the final HTML in headless Chrome/Edge/Chromium—checking for zero `pageerror` / `console.error`, loaded library globals, rendered KaTeX (no raw `$$`), non-blank canvas/SVG, and zero `NaN`/`Infinity`/`undefined` before and after interacting with sliders/buttons. Failed checks trigger up to **3** stateless repair attempts.

---

## Setup & Running

1. Install Python dependencies (and ensure Chrome, Edge, or `playwright install chromium` is available for browser validation):

   ```powershell
   pip install -r LLM/requirements.txt
   ```

2. Copy `LLM/.env.example` to `LLM/.env` and set your API key:

   ```env
   GEMINI_API_KEY=your_google_api_key_here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash
   MAX_CONTEXT_EXAMPLES=3
   LLM_API_RETRIES=2
   LLM_TIMEOUT_SECONDS=90
   ENABLE_WEB_SEARCH=false
   ```

   > **Note:** `LLM_MODEL` and `LLM_FALLBACK_MODELS` take precedence over legacy `GEMMA_MODEL` / `GEMMA_FALLBACK_MODELS` if both are set.

3. Start the FastAPI server from the repository root:

   ```powershell
   uvicorn LLM.main:app --reload
   ```

---

## How to Use & Test

### Option 1: Built-in Visual Playground (Recommended)

1. Open `http://127.0.0.1:8000/` in your browser (served by `GET /` from `LLM/static/playground.html`).
2. Enter a topic (e.g., `simple pendulum`, `damped spring mass oscillator`, `ideal gas law`) or click a quick-topic chip.
3. Click **Test Research (Stage 1)** to call `POST /research` and inspect the parsed theory, equations, parameters, and raw brief JSON.
4. Click **Build Simulation (Stage 1 + 2)** to call `POST /generate?debug=true`:
   * **Live Simulation** tab renders the generated page inside `<iframe sandbox="allow-scripts" srcdoc="...">` and enables **Download HTML**.
   * **Stage 1 Brief** tab displays the structured research output.
   * **Attempt Logs & HTML** tab shows Stage 1 / Stage 2 / Playwright attempt logs and the full generated HTML source.

### Option 2: Test Endpoints via `curl` (PowerShell)

* Health check:
  ```powershell
  curl.exe --noproxy "*" -s http://127.0.0.1:8000/health
  ```
* Stage 1 research only:
  ```powershell
  curl.exe --noproxy "*" -s -X POST "http://127.0.0.1:8000/research" -H "Content-Type: application/json" -d '{\"topic\": \"simple pendulum\"}'
  ```
* Full two-stage generation with debug brief & attempt logs:
  ```powershell
  curl.exe --noproxy "*" -s -X POST "http://127.0.0.1:8000/generate?debug=true" -H "Content-Type: application/json" -d '{\"topic\": \"simple pendulum\"}'
  ```

### Option 3: Automated Test Suite (No API Key Needed)

Run both the Node helper tests and the 23 Python unit + headless Playwright tests from the repository root:

```powershell
node LLM/tests/test_sim_helpers.mjs
python -m unittest discover -s LLM/tests -v
```

What the tests cover:
* `test_sim_helpers.mjs` — `rk4` numerical accuracy and `drawAxes` coordinate mapping.
* `test_phase1.py` — Stage 1 Pydantic validation, error-feedback retry, `/health`, and `/research`.
* `test_phase2.py` — pinned CDN URLs/SRI hashes, external tag stripping, CSP rules, `extract_raw_html()`, brief-driven metadata, and `/generate`.
* `test_phase3.py` — live headless Playwright checks (`pageerror`, CSP `fetch` blocking, raw `$$`, blank canvas, `NaN` slider interaction) and stateless 3-attempt repair loop.
* `test_phase4.py` — schema + Playwright validation of all 3 examples in `LLM/examples/`, TF-IDF retrieval (`k=1` raw HTML in Stage 2), `DuckDuckGoWikipediaSearchProvider`, `GemmaClient` retry/fallback, and playground `iframe` sandbox check.

---

## Endpoints

* `GET /` — Single-page visual playground (`LLM/static/playground.html`).
* `GET /health` — Service status, active model name, and `web_search_enabled` flag.
* `POST /research` — Body `{"topic": "..."}` → returns `{"topic", "brief", "attempts", "web_search_used"}`.
* `POST /generate?debug=false` — Body `{"topic": "..."}` → returns `{"title", "explanation", "equations", "libraries", "html"}` (or HTTP `422` with `error`, `detail`, and optional `attempt_logs` if all 3 Stage 2 attempts fail). Pass `?debug=true` to also include `brief` and `attempt_logs`.

*(Caching is intentionally omitted here because the main Express/MongoDB backend handles caching.)*

---

## How to Add a Few-Shot Example

Drop a `.json` file into `LLM/examples/` following `simple_pendulum.json`, `projectile_motion.json`, or `acid_base_titration.json`:

```json
{
  "topic": "Topic Name",
  "keywords": ["keyword1", "keyword2"],
  "brief": { "...": "valid KnowledgeBrief JSON" },
  "output": {
    "title": "...",
    "explanation": "...",
    "equations": ["..."],
    "libraries": [],
    "html": "<!DOCTYPE html>..."
  }
}
```

`LLM/retrieval.py` reads `LLM/examples/*.json` dynamically: Stage 1 uses up to `MAX_CONTEXT_EXAMPLES` closest briefs, and Stage 2 injects the **single closest** (`k=1`) example's raw `output.html`. Do **not** include `<script src>` or `<link>` tags in `output.html`; `inject_security_and_libraries()` injects pinned tags and CSP automatically.

---

## How to Add a Library to the Catalog

1. Pin an exact version from `cdn.jsdelivr.net` or `cdnjs.cloudflare.com` (never `latest`) and compute its `sha384-...` SRI hash.
2. Add a `LibrarySpec` entry in `LLM/libraries.py` inside `LIBRARY_CATALOG` with `name`, `global_name`, `version`, `when_to_use`, `scripts`, `styles`, and `usage_snippet`.
3. Add the library name to `CATALOG_LIBRARY_NAMES` in `LLM/research/stage1.py`.
