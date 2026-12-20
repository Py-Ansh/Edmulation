# Edmulation

**Turn any science or math concept into a live, interactive 2D/3D simulation — just by describing it.**

Edmulation is an AI-powered educational simulation platform designed to solve one of the biggest problems in learning science: **the visualisation gap**.

---

## The Problem

Most students learn physics, chemistry, biology, and mathematics from **static textbook diagrams, chalkboards, and memorized formulas**.

* A static image of a double pendulum cannot show **chaos** or sensitivity to initial conditions.
* Writing the Lorentz force equation $\vec{F} = q(\vec{E} + \vec{v} \times \vec{B})$ on paper does not let you *see* how a charged particle bends when you flip a magnetic field.
* Reading about action potentials in a neuron is far harder than watching sodium and potassium currents spike in real time as you adjust the stimulus.

Because students cannot interact with the concepts, they end up **memorizing formulas instead of understanding how systems actually behave**.

---

## Our Solution: Interactive Visualisation

People understand complex ideas dramatically faster — especially in science — when they can **see them move, change the variables, and watch what happens immediately**.

Edmulation lets anyone:

1. **Type a topic or upload a diagram/image** (for example: *"projectile motion with air drag"*, *"cell division"*, or a photo of a circuit/physics problem).
2. **Choose their view (`2D Only`, `2D + 3D`, or `3D Only`) and AI model.**
3. **Get a complete, working, browser-based lab** — complete with sliders, presets, Play/Pause/Reset controls, live telemetry, real-time graphs, and properly formatted equations.
4. **Ask questions right beside the simulation** using the built-in AI Assistant chat.
5. **Refine the simulation with AI edits** while keeping full **version history** (`v1`, `v2`, `v3`, ...) so previous versions are never lost.

---

## How Edmulation Helps Students Understand Better

* **See Cause and Effect Instantly:** Drag a slider (mass, velocity, voltage, density, field strength) and immediately watch both the animation and graphs respond together.
* **Connect Math to Motion:** Governing equations are rendered cleanly with KaTeX right beside the live simulation, linking abstract symbols to real visual behavior.
* **Switch Between 2D & 3D Views:** Inspect complex systems from any angle in 3D, or switch to a clear 2D schematic view for quantitative reading and measurements.
* **Explore Without Fear of Breaking Anything:** Built-in version control lets students tweak simulations using plain English prompts and jump back to any earlier version with one click.
* **Learn Guided by AI:** Every simulation comes with a collapsible **Ask AI** chat sidebar — and a dedicated **AI Tutor** page — to explain concepts, derivations, and "what-if" questions step by step.
* **Start Exploring Immediately:** Every new account is automatically populated with **7 ready-made showcase labs** from `Presentable Simulations/` so users can experience interactive science the moment they sign in.

---

## Key Features

* **Prompt & Image-to-Simulation Generation:** Create custom physics, chemistry, biology, and math labs from a text prompt and/or an uploaded reference image.
* **Selectable Gemini Models:** Choose from a dropdown embedded directly inside the prompt bar:
  * Gemini 4 Carbon (`gemini-4-carbon`)
  * Gemini 4 Neon (`gemini-4-neon`)
  * Gemini Helium (`gemini-helium`)
  * Gemini 4 Hydrogen (`gemini-4-hydrogen`)
  * Gemini 3.8 Flash (`gemini-3.8-flash`)
  * Gemini 3.6 Flash (`gemini-3.6-flash`)
  * Gemini 3 Flash (`gemini-3-flash-preview`)
  * Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`)
* **Multi-Key Rotation (Same Model):** FastAPI rotates across up to 4 configured Gemini API keys on transient `503`/rate-limit errors while strictly respecting the model you selected.
* **Two-Stage Validated Pipeline:**
  * **Stage 1 (Research & Blueprint):** Generates a structured Pydantic-validated `KnowledgeBrief` plus a detailed simulation blueprint.
  * **Stage 2 (Build & Verify):** Builds standalone HTML using pinned CDN libraries (Tailwind CSS v4, Three.js r187, Chart.js 4.6.3, KaTeX 0.19.1 + `mhchem`), injects strict CSP rules, runs static JS syntax checks, and validates the rendered page inside **headless Playwright** (with up to 3 automatic repair attempts and SQLite error memory).
* **AI Editing + Version Control:** Owners can edit any of their simulations with plain-English instructions via `POST /api/simulations/:id/ai-edit`. Every edit appends a new version (`v1`, `v2`, `v3`, ...) with non-destructive one-click **Restore**.
* **Real-Time AI Chat & AI Tutor:** Socket.IO-powered contextual assistant inside every simulation viewer (`/simulation/[slug]`) plus a dedicated `/aitutor` workspace supporting attachments.
* **Public Explore & Personal Dashboard:** Keep simulations private in `/dashboard`, publish them to `/explore`, filter by category/search, and manage metadata or visibility.
* **Default Showcase Seeding:** New accounts automatically receive all `.html` simulations inside `Presentable Simulations/` in their own database records with full AI chat access.

---

## Architecture

```mermaid
flowchart LR
    U["Student Browser (Next.js 16)"] -->|REST + JWT| B["Express 5 API + Socket.IO"]
    U <-->|Realtime AI Chat| B
    B <-->|Simulations, Versions, Users, Chats| M[("MongoDB (Mongoose)")]
    B -->|POST /generate, POST /edit| F["FastAPI LLM Pipeline (LLM/)"]
    F --> G["Google Gemini API (Multi-Key Rotation)"]
    F --> P["Headless Playwright Validator + SQLite Error Memory"]
    F -->|Validated HTML| B
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 16.5 (Turbopack), React 19, Tailwind CSS v4, Axios, Socket.IO Client, KaTeX, Three.js, React Markdown |
| **Main Backend** | Node.js, Express 5, MongoDB & Mongoose 9, Socket.IO 4, JWT + bcryptjs auth, `@google/genai` |
| **LLM Service** | Python, FastAPI, Uvicorn, Pydantic, `google-genai`, Playwright, SQLite3 (error memory), optional DuckDuckGo/Wikipedia search |
| **Generated Labs** | HTML5 Canvas, Three.js r187 (`OrbitControls` + `RoomEnvironment`), Chart.js 4.6.3, KaTeX 0.19.1 + `mhchem`, Tailwind CSS v4 |

---

## Project Structure

```text
Edmulation/
├── frontend/                 # Next.js web app (Explore, Dashboard, Viewer, Edit, AI Tutor)
├── backend/                  # Express API, MongoDB models, Auth, Socket.IO AI Chat, Version Control
├── LLM/                      # Standalone FastAPI two-stage simulation generator & Playwright validator
├── Presentable Simulations/  # 7 default showcase HTML labs auto-seeded for every new account
└── README.md
```

---

## Showcase Simulations Included

Every new user account automatically receives these interactive labs from `Presentable Simulations/`:

| Simulation | Subject | View Mode |
| :--- | :--- | :--- |
| **Archimedes' Principle Studio** | Physics | 2D + 3D |
| **Supercritical Fission Core Studio** | Physics | 3D |
| **Cell Division Studio** | Biology | 2D + 3D |
| **Double Pendulum Studio** | Physics | 2D + 3D |
| **Hodgkin-Huxley Studio** | Biology | 2D + 3D |
| **Lorentz Force Studio** | Physics | 2D + 3D |
| **Nuclear Reactor Core Studio** | Physics | 3D |

---

## Getting Started

Run the three services locally in separate terminals.

### 1. FastAPI LLM Pipeline (`LLM/`)

```powershell
pip install -r LLM/requirements.txt
copy LLM\.env.example LLM\.env
```

Fill in 1 to 4 Gemini API keys in `LLM/.env`:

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

Start the FastAPI service (port `8000`):

```powershell
uvicorn LLM.main:app --reload
```

> See [LLM/README.md](LLM/README.md) for standalone playground testing, endpoints, and unit tests.

### 2. Express + MongoDB Backend (`backend/`)

```powershell
cd backend
npm install
```

Create `backend/.env` with:

```env
PORT=5000
MONGO_URI=your_mongodb_connection_string
ACCESS_TOKEN_SECRET=your_access_token_secret
REFRESH_TOKEN_SECRET=your_refresh_token_secret
FRONTEND_URL=http://localhost:3000
LLM_SERVICE_URL=http://127.0.0.1:8000
LLM_TIMEOUT_MS=900000
GEMINI_API_KEY=your_gemini_api_key_for_chat
YOUTUBE_API_KEY=optional_youtube_api_key
```

Start the Express backend (port `5000`):

```powershell
npm start
```

### 3. Next.js Frontend (`frontend/`)

```powershell
cd frontend
npm install
```

Create `frontend/.env.local` with:

```env
NEXT_PUBLIC_API_URL=http://localhost:5000/api
NEXT_PUBLIC_BACKEND_URL=http://localhost:5000
NEXT_PUBLIC_SOCKET_URL=http://localhost:5000
```

Start the development server (port `3000`):

```powershell
npm run dev
```

Open [http://localhost:3000](http://localhost:3000), register an account, and explore your seeded simulations on `/dashboard` or generate a brand-new one from `/explore`.

---

## Security

* All simulation HTML is rendered inside a sandboxed `<iframe sandbox="allow-scripts" srcdoc="...">` **without** `allow-same-origin`, preventing generated scripts from accessing the host origin or user session.
* Generated pages produced by the FastAPI pipeline include a strict `Content-Security-Policy` meta tag with `connect-src 'none'`, `form-action 'none'`, `frame-src 'none'`, and `object-src 'none'`.
* AI edit, version restore, metadata updates, deletion, and visibility controls strictly verify simulation ownership on the server.
