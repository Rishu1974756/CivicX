# Deployment & Operations Guide — CivicX

## 1. Local Startup & Stop Commands (Isolated Ports `5174` / `8000`)

CivicX runs independently of unrelated local apps on dedicated ports (`5174` frontend, `8000` backend):

- **Start CivicX (recommended from repo root):**
  ```powershell
  .\start_civicx.ps1
  ```
- **Start Backend only (`http://127.0.0.1:8000`, Swagger `http://127.0.0.1:8000/docs`):**
  ```powershell
  .\start_backend.ps1
  ```
- **Start Frontend only (`http://localhost:5174`, `strictPort` enabled):**
  ```powershell
  .\start_frontend.ps1
  ```
- **Stop CivicX safely (terminates only CivicX processes on ports `8000` / `5174`):**
  ```powershell
  .\stop_civicx.ps1
  ```

## 2. Pre-Deployment Security & Infrastructure Checklist
- [ ] Generate a strong `JWT_SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- [ ] Set `APP_ENV=production` and restrict `CORS_ORIGINS` strictly to your deployed Vercel HTTPS origin (never `*`).
- [ ] Verify MongoDB Atlas TLS, database user credentials, and network access for Render egress IPs.
- [ ] Configure `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET` (secrets stay strictly on backend).
- [ ] Configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI=https://<your-vercel-domain>/auth/google/callback` in both Render env vars and Google Cloud Console.
- [ ] Provision persistent storage or a remote ChromaDB host (`CHROMA_SERVER_HOST` / `CHROMA_SERVER_PORT`) — ephemeral container filesystems on stateless PaaS tiers reset across deploys.
- [ ] Keep unapproved integrations (`SWACHHATA_*`, `DIGIT_PGR_ENABLED=false`, `EMAIL_DISPATCH_ENABLED=false`) disabled unless official credentials and authorization exist.

## 3. Production Architecture & Platform Configuration

### A. Backend on Render (`render.yaml`)
- Blueprint file: `render.yaml` (`uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`).
- Health check path: `/health` (returns live database ping/index readiness, RAG status, and non-secret provider readiness).

### B. Frontend on Vercel (`frontend/vercel.json`)
- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable in Vercel: `VITE_API_BASE_URL=https://<your-render-backend-domain>`
- SPA fallback rewrite: configured in `frontend/vercel.json` so React Router routes (`/login`, `/register`, `/auth/google/callback`, `/report`, `/complaints`, `/profile`) load directly without 404s.

## 4. Automated Verification Commands

```powershell
# Complete Python suite (unit, Atlas DB migrations, OAuth, integrations, Playwright E2E, security)
.\.venv\Scripts\python.exe -m pytest backend/tests tests -v

# Frontend unit tests & TypeScript production bundle
cd frontend
npm test
npm run build
```
