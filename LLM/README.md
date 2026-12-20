# Edmulation LLM Simulation Pipeline

Standalone two-stage FastAPI service inside `LLM/` that turns a physics, chemistry, biology, or mathematics topic into a self-contained, CSP-hardened interactive HTML5 simulation using **Google GenAI** (model selected per request by the frontend: `gemini-4-carbon`, `gemini-4-neon`, `gemini-helium`, `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3-flash-preview`, or `gemini-3.5-flash-lite`; aliases `gemini-4-helium` and `gemini-3-flash` are also accepted).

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

1. **Stage 1 — Research & Master Prompt Architect (`LLM/research/stage1.py`):**
   * Takes a topic string (plus optional image and optional DuckDuckGo + Wikipedia snippets when `ENABLE_WEB_SEARCH=true`).
   * Produces two delimited sections: `===BRIEF_JSON===` (validated with Pydantic against `KnowledgeBrief`: `summary`, `core_theory`, LaTeX `equations` with SI units, interactive `parameters`, `derived_quantities`, `numerical_method`, 4 `visualization.graphs`, and `recommended_libraries`) and `===DETAILED_PROMPT===` (an exhaustive, mode-aware blueprint supporting `"2d"`, `"both"`, or `"3d"` rendering, `#050507` Tailwind v4 dark-instrument layout, physics engine, 8+ presets, 4 linear-axis Chart.js graphs, KaTeX + `mhchem` equations, and QA checklist). Retries once automatically on schema or missing-section errors.
2. **Stage 2 — Build & Validate (`LLM/stage2.py`, `LLM/validator.py`):**
   * Consumes Stage 1's `detailed_prompt` directly together with canonical Stage 1 equations, numerical method, and recorded Playwright error pitfalls (`LLM/error_memory.py`).
   * The model outputs **raw HTML only** (`<!DOCTYPE html>` to `</html>`, extracted via `extract_raw_html()`), while `title`, `explanation`, `equations`, `libraries`, and `render_mode` are populated from `KnowledgeBrief` / request settings.
   * Resolves pinned libraries from `LLM/libraries.py` (`tailwindcss`, `threejs` `0.187.0` + `OrbitControls` + `RoomEnvironment`, `chartjs` `4.6.3`, `katex` `0.19.1` + `mhchem`), runs static JS `node --check`, injects CSP + tags, and runs headless Playwright checks (`40s` page-load timeout with graceful timeout error handling) with up to 3 repair attempts.

---

## Setup & Running

1. Install Python dependencies (and ensure Chrome, Edge, or `playwright install chromium` is available for browser validation):

   ```powershell
   pip install -r LLM/requirements.txt
   ```

2. Copy `LLM/.env.example` to `LLM/.env` and set up to **4 API keys** (`GEMINI_API_KEY`..`GEMINI_API_KEY_4` or comma-separated `GEMINI_API_KEYS`):

   ```env
   GEMINI_API_KEY=your_google_api_key_here
   GEMINI_API_KEY_2=
   GEMINI_API_KEY_3=
   GEMINI_API_KEY_4=
   LLM_THINKING_LEVEL=HIGH
   LLM_API_RETRIES=2
   LLM_TIMEOUT_SECONDS=300
   ENABLE_WEB_SEARCH=false
   ```

   > **Note:** Model selection comes strictly from each frontend request (`model` field). On `503`/transient errors, `GemmaClient` rotates across the configured API keys for that chosen model only without switching models automatically.

3. Start the FastAPI server from the repository root:

   ```powershell
   uvicorn LLM.main:app --reload
   ```

---

## How to Use & Test

### Option 1: Built-in Visual Playground (Recommended)

1. Open `http://127.0.0.1:8000/` in your browser (served by `GET /` from `LLM/static/playground.html`).
2. Enter a topic (e.g., `simple pendulum`, `damped spring mass oscillator`, `ideal gas law`) or upload a reference image.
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
  curl.exe --noproxy "*" -s -X POST "http://127.0.0.1:8000/research" -H "Content-Type: application/json" -d '{\"topic\": \"simple pendulum\", \"model\": \"gemini-4-hydrogen\"}'
  ```
* Full two-stage generation with debug brief & attempt logs:
  ```powershell
  curl.exe --noproxy "*" -s -X POST "http://127.0.0.1:8000/generate?debug=true" -H "Content-Type: application/json" -d '{\"topic\": \"simple pendulum\", \"model\": \"gemini-4-hydrogen\", \"render_mode\": \"both\"}'
  ```

### Option 3: Automated Test Suite (No API Key Needed)

Run the Python unit + headless Playwright test suite from the repository root:

```powershell
python -m unittest discover -s LLM/tests -v
```

What the tests cover:
* `test_phase1.py` — Stage 1 Pydantic validation, error-feedback retry, `/health`, and `/research`.
* `test_phase2.py` — pinned CDN URLs/SRI hashes, external tag stripping, CSP rules, `extract_raw_html()`, brief-driven metadata, and `/generate`.
* `test_phase3.py` — live headless Playwright checks (`pageerror`, CSP `fetch` blocking, raw `$$`, blank canvas, `NaN` slider interaction, `40s` timeout error handling) and stateless 3-attempt repair loop.
* `test_phase4.py` — search provider, `GemmaClient` key rotation & 503 handling, SQLite error memory, image upload, `/edit`, `render_mode` (`2d`, `3d`, `both`), and playground `iframe` sandbox check.

---

## Endpoints

* `GET /` — Single-page visual playground (`LLM/static/playground.html`) with optional image upload and text-only simulation editing.
* `GET /health` — Service status, model mode, `api_keys_configured`, `thinking_level`, and `web_search_enabled` flag.
* `GET /errors` — Inspect recurring Playwright validation mistakes saved in SQLite3 (`LLM/data/playwright_errors.db`, passed into Stage 2 prompts).
* `POST /research` — Body `{"topic": "...", "model": "...", "render_mode": "both", "image": {"mime_type": "image/png", "data": "<base64>"}}` (`image` optional) → returns `{"topic", "brief", "attempts", "web_search_used"}`.
* `POST /generate?debug=false` — Body `{"topic": "...", "model": "...", "render_mode": "both", "image": ...}` (`image` optional) → returns `{"title", "explanation", "equations", "libraries", "render_mode", "html"}` (or HTTP `422` with `error`, `detail`, and optional `attempt_logs` if all 3 Stage 2 attempts fail). Pass `?debug=true` to also include `brief` and `attempt_logs`.
* `POST /edit?debug=false` — Text-only follow-up edit on an existing simulation (`{"instruction": "...", "current_html": "...", "model": "...", ...}`) → returns updated `GenerateResponse` validated by Playwright.

*(Caching is intentionally omitted here because the main Express/MongoDB backend handles caching.)*

---

## How to Add a Library to the Catalog

1. Pin an exact version from `cdn.jsdelivr.net` or `cdnjs.cloudflare.com` (never `latest`) and compute its `sha384-...` SRI hash.
2. Add a `LibrarySpec` entry in `LLM/libraries.py` inside `LIBRARY_CATALOG` with `name`, `global_name`, `version`, `when_to_use`, `scripts`, `styles`, and `usage_snippet`.
3. Add the library name to `CATALOG_LIBRARY_NAMES` in `LLM/research/stage1.py`.
