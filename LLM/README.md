# Edmulation LLM Simulation Pipeline

Standalone two-stage FastAPI service inside `LLM/` that turns a physics, chemistry, or mathematics topic into a self-contained, CSP-hardened interactive HTML simulation using **Gemma 4 31B** (`gemma-4-31b-it` via Google's `google-genai` API).

## Security Requirement for Consumers

> **IMPORTANT:** Any frontend or backend embedding the returned `html` string **MUST** render it inside a sandboxed `<iframe>` **without** `allow-same-origin`:
>
> ```html
> <iframe sandbox="allow-scripts" srcdoc="..."></iframe>
> ```
>
> Never add `allow-same-origin` alongside `allow-scripts` — doing so would let generated simulation JavaScript escape the sandbox and access the host origin. Each generated page also includes a strict `<meta http-equiv="Content-Security-Policy">` with `connect-src 'none'`, `form-action 'none'`, and `frame-src 'none'`.

---

## Setup & Running

1. Install Python dependencies (and ensure Chrome/Edge or Playwright Chromium is installed):

   ```powershell
   pip install -r LLM/requirements.txt
   ```

2. Create `LLM/.env` from `LLM/.env.example`:

   ```env
   GEMINI_API_KEY=your_google_api_key_here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash
   MAX_CONTEXT_EXAMPLES=3
   LLM_TIMEOUT_SECONDS=90
   ENABLE_WEB_SEARCH=false
   ```

3. Start the FastAPI server from the repository root:

   ```powershell
   uvicorn LLM.main:app --reload
   ```

4. Open the built-in visual test playground at `http://127.0.0.1:8000/` to test Stage 1 Research and Stage 2 Simulation Building in a sandboxed iframe.

---

## Endpoints

* `GET /` — Single-page visual playground to test `/research` and `/generate` interactively.
* `GET /health` — Service status, active model name, and `web_search_enabled` flag.
* `POST /research` — Body `{"topic": "..."}` → returns validated Stage 1 `KnowledgeBrief`.
* `POST /generate?debug=false` — Body `{"topic": "..."}` → runs Stage 1 + Stage 2 + Playwright browser validation (up to 3 attempts) and returns `{"title", "explanation", "equations", "libraries", "html"}`. Pass `?debug=true` to also include `brief` and `attempt_logs`.

*(Caching is intentionally omitted here because the main Express/MongoDB backend handles caching.)*

---

## How to Add a Few-Shot Example

Drop a `.json` file into `LLM/examples/` following the structure of `simple_pendulum.json`, `projectile_motion.json`, or `acid_base_titration.json`:

```json
{
  "topic": "Topic Name",
  "keywords": ["keyword1", "keyword2"],
  "brief": { "...": "valid KnowledgeBrief JSON" },
  "output": {
    "title": "...",
    "explanation": "...",
    "equations": ["..."],
    "libraries": ["chartjs", "katex"],
    "html": "<!DOCTYPE html>..."
  }
}
```

`LLM/retrieval.py` reads `LLM/examples/*.json` dynamically and retrieves the 2 closest examples per topic for both Stage 1 and Stage 2. Do **not** include `<script src>` or `<link>` tags in `output.html`; `inject_security_and_libraries()` injects pinned tags and CSP automatically.

---

## How to Add a Library to the Catalog

1. Pin an exact version from `cdn.jsdelivr.net` or `cdnjs.cloudflare.com` (never `latest`) and compute its `sha384-...` SRI hash.
2. Add a `LibrarySpec` entry in `LLM/libraries.py` inside `LIBRARY_CATALOG` with `name`, `global_name`, `version`, `when_to_use`, `scripts`, `styles`, and `usage_snippet`.
3. Add the library name to `CATALOG_LIBRARY_NAMES` in `LLM/research/stage1.py`.

---

## Running Tests

```powershell
node LLM/tests/test_sim_helpers.mjs
python -m unittest discover -s LLM/tests -v
```

