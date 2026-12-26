# Deployment

Edmulation runs as three services: the Next.js frontend on Vercel, the Express backend on Pterodactyl, and the FastAPI simulation service on Pterodactyl. MongoDB should be hosted separately, such as MongoDB Atlas.

## 1. Prepare MongoDB

Create a MongoDB database and a database user. Allow connections from the backend server's outbound IP address. Keep the connection string private; it belongs only in the backend environment variables.

## 2. Deploy the simulation service

Create a Python Pterodactyl server from the repository. Install the packages in `LLM/requirements.txt`, set a persistent writable data directory for `LLM/data`, and assign a port allocation. Start it from the repository root with:

```sh
uvicorn LLM.main:app --host 0.0.0.0 --port ${PORT}
```

Set `PORT` to the allocation assigned to this server. If the egg provides the port under a different variable name, use that variable in the startup command.

The service runs generated HTML through Playwright and also uses Node.js for JavaScript syntax checks. The Python image therefore needs Node.js, Chromium, and Chromium's system libraries. Install the browser with `playwright install chromium` during image setup. If the egg cannot install system packages, use a Pterodactyl-compatible custom image that includes these dependencies.

Add the following variables in the Pterodactyl startup environment:

```env
GEMINI_API_KEY=your_google_api_key
LLM_THINKING_LEVEL=HIGH
LLM_API_RETRIES=2
LLM_TIMEOUT_SECONDS=300
ENABLE_WEB_SEARCH=false
```

The `/health` endpoint should return `{"status":"ok", ...}`. Keep this service reachable only by the backend where possible. If it needs a public allocation, use HTTPS and firewall access to the backend.

## 3. Deploy the backend

Create a Node.js Pterodactyl server from the repository and use `backend` as its working directory. Install dependencies with `npm ci`, assign the server port, and start with `npm start`. The process listens on `PORT`.

Set these variables in the Pterodactyl environment. Replace the example values with the real MongoDB URI, Vercel origin, and service URL:

```env
NODE_ENV=production
PORT=5000
MONGO_URI=mongodb+srv://USER:PASSWORD@HOST/edmulation
FRONTEND_URL=https://your-project.vercel.app
LLM_SERVICE_URL=http://LLM_SERVER_ADDRESS:LLM_PORT
LLM_TIMEOUT_MS=900000
ACCESS_TOKEN_SECRET=long-random-secret
REFRESH_TOKEN_SECRET=another-long-random-secret
GEMINI_API_KEY=your_google_api_key
YOUTUBE_API_KEY=
```

Use separate, randomly generated values for the access and refresh secrets. `GEMINI_API_KEY` is used by the backend's AI tutor; the simulation service has its own Gemini key setting. `YOUTUBE_API_KEY` is optional.

Make sure the backend can connect to the LLM service at `LLM_SERVICE_URL`. Pterodactyl servers on separate nodes may not share a private network; in that case expose the LLM port through a secured HTTPS endpoint and restrict access to the backend. Keep `LLM_TIMEOUT_MS` at least as high as the maximum expected generation time.

Put an HTTPS reverse proxy in front of the backend, or use a host-provided TLS endpoint. It must support WebSocket upgrades for Socket.IO and allow long-running simulation generation requests. The backend health check is `GET /health`.

The backend stores chat attachments in `backend/uploads`. Mount persistent storage there if attachments must survive server reinstalls or container replacement. The LLM error memory database is stored under `LLM/data` and should also use persistent storage.

## 4. Deploy the frontend to Vercel

Import the repository into Vercel and set the project root directory to `frontend`. Use the standard Next.js install and build settings (`npm install` and `npm run build`). Add these environment variables for Production, then redeploy:

```env
NEXT_PUBLIC_API_URL=https://your-backend-domain.example/api
NEXT_PUBLIC_SOCKET_URL=https://your-backend-domain.example
NEXT_PUBLIC_BACKEND_URL=https://your-backend-domain.example
```

`NEXT_PUBLIC_SOCKET_URL` is the backend origin, without `/api`. `NEXT_PUBLIC_BACKEND_URL` is used to load chat attachments. These values are public and must not contain secrets.

The backend's `FRONTEND_URL` must exactly match the deployed Vercel origin, including `https://` and without a trailing slash. Production refresh cookies use `SameSite=None` and `Secure` so login works across the Vercel and backend domains. The backend must be served over HTTPS for those cookies to work.

## 5. Confirm the deployment

Open the backend `/health` and LLM `/health` endpoints. Then check the Vercel site for registration, login, simulation listing, generation, and AI Tutor connection. Browser developer tools should show the Socket.IO connection upgraded to WebSocket and no blocked refresh-cookie requests.

For local development, use the defaults in the code (`http://localhost:5000` for the backend and `http://127.0.0.1:8000` for the LLM service), with `NODE_ENV` set to a non-production value.
