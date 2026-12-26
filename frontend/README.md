# Edmulation Frontend

Next.js 16 web application for **Edmulation** — allowing students to discover, generate, interact with, edit (with version control), and learn from AI-powered 2D/3D educational simulations.

---

## Key Pages & Features

* **`/`** — Landing page introducing Edmulation.
* **`/explore`** — Prompt bar to generate a new simulation from text and/or an attached reference image, featuring:
  * Embedded **AI model dropdown** inside the prompt textbox (8 Gemini models shared from `lib/models.js`).
  * **`2D Only` / `2D + 3D` / `3D Only`** render mode selector.
  * Searchable, filterable gallery of public simulations.
* **`/dashboard`** — Personal library of your simulations (including the 7 default showcase labs from `Presentable Simulations/` automatically seeded for new accounts), with visibility, settings, edit, and delete controls.
* **`/simulation/[slug]`** — Interactive simulation viewer:
  * Renders simulations inside a sandboxed `<iframe sandbox="allow-scripts" srcdoc="...">` (without `allow-same-origin`).
  * Collapsible **Ask AI** Socket.IO assistant sidebar (`components/SidebarChat.js`) with a draggable split pane.
  * Owner-only **`Edit vN`** quick link on the right edge leading to the edit & version-control page.
* **`/simulation/[slug]/edit`** — Owner-only editor with:
  * **Edit with AI** (plain-English instructions, 8-model dropdown, optional view-mode override).
  * **Version history** (`v1`, `v2`, `v3`, ...) with active badge and non-destructive **Restore** buttons.
  * **Basic information** form to edit name, description, category, and tags.
* **`/aitutor`** — Dedicated AI Tutor chat workspace with attachment support.
* **`/login` & `/register`** — JWT authentication pages.

---

## Setup & Running

1. Install dependencies:

   ```powershell
   cd frontend
   npm install
   ```

2. Create `frontend/.env.local`:

   ```env
   NEXT_PUBLIC_API_URL=http://localhost:5000/api
   NEXT_PUBLIC_BACKEND_URL=http://localhost:5000
   NEXT_PUBLIC_SOCKET_URL=http://localhost:5000
   ```

3. Start the dev server (or build for production):

   ```powershell
   npm run dev
   ```

   Production build check:

   ```powershell
   npm run build
   ```

Open [http://localhost:3000](http://localhost:3000). Make sure the Express backend (`backend/`, port `5000`) and FastAPI LLM service (`LLM/`, port `8000`) are running for generation, editing, and AI chat.

---

## Key Frontend Files

* `lib/models.js` — Shared list of selectable Gemini models and render modes.
* `lib/simulation.js` — API helpers for `generate`, `save`, `getMySimulations`, `getAll`, `getBySlug`, `update`, `aiEdit`, `getVersions`, `restoreVersion`, `delete`, and `changeVisibility`.
* `app/explore/page.js` — Generation prompt bar (with embedded model dropdown & image compression under Express's `1 MB` JSON limit) and public simulation gallery.
* `app/simulation/[slug]/SimulationClient.js` — Sandboxed iframe viewer, split-pane **Ask AI** chat, and owner **`Edit vN`** tab.
* `app/simulation/[slug]/edit/EditSimulationClient.js` — AI edit form, version history list with restore, and metadata editor.
