# CivicX — Development & Production Deployment Guide

## 1. Local Development Environment (Strict Port Isolation)
CivicX uses isolated local ports (`5174` frontend, `8000` backend) to avoid colliding with any unrelated local projects.

- **Start full stack (`start_civicx.ps1`):** checks ports `8000` & `5174` are free, then launches `start_backend.ps1` (`uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload`) and `start_frontend.ps1` (`npm.cmd run dev:civicx`).
- **Stop cleanly (`stop_civicx.ps1`):** terminates only CivicX processes on `8000`/`5174`.

## 2. Environment Variable Reference (No Secrets Exposed)

### Backend (`.env` / Render Environment Variables)
| Variable | Purpose | Notes |
|---|---|---|
| `APP_ENV`, `APP_MODE` | Runtime mode (`development`/`production`) & grievance router (`demo`/`production`) | Keep `APP_MODE=demo` unless live authorized gov credentials are active |
| `JWT_SECRET_KEY`, `CORS_ORIGINS`, `FRONTEND_URL`, `BACKEND_URL` | Auth signing, strict CORS allowlist, OAuth redirects | Never use `*` for `CORS_ORIGINS` in production |
| `RATE_LIMIT_ENABLED` | Sliding-window API rate limiter toggle | `true` in staging/production |
| `MONGODB_URI`, `MONGODB_DB_NAME` | Atlas SRV connection string & DB (`one_click_report`) | Enable Atlas IP allowlist for Render egress IPs |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL` | Multimodal image classification & complaint/email LLM | Server-side only; timeouts enforced |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Evidence photo storage under `civicx/` | Never expose secrets to frontend |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google OAuth 2.0 PKCE sign-in | Update redirect URI to `https://<vercel-domain>/auth/google/callback` |
| `EMBEDDING_MODEL`, `CHROMA_PERSIST_DIR`, `CHROMA_SERVER_HOST`, `CHROMA_SERVER_PORT` | HuggingFace + ChromaDB RAG vector store | Use managed/persistent Chroma host on stateless PaaS |
| `DEMO_RECIPIENT_EMAIL`, `DEMO_APPROVED_REPLY_SENDERS`, `EMAIL_PROVIDER`, `EMAIL_DISPATCH_ENABLED` | Safe demo email routing & reply allowlist | Only approved demo addresses allowed when `APP_MODE=demo` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | Optional SMTP transport for demo emails | Use App Password / OAuth, never raw account passwords |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, `GMAIL_SERVICE_EMAIL`, `GMAIL_MONITORING_ENABLED`, `GMAIL_POLL_INTERVAL_SECONDS` | CivicX dedicated service inbox polling (LangGraph agent) | Default interval `300` seconds |
| `SWACHHATA_API_BASE_URL`, `SWACHHATA_VENDOR_NAME`, `SWACHHATA_ACCESS_KEY` | Official Swachhata partner API credentials | Optional; disabled until official onboarding |
| `DIGIT_PGR_ENABLED`, `DIGIT_PGR_BASE_URL`, `DIGIT_PGR_TENANT_ID`, `DIGIT_PGR_AUTH_TOKEN` | eGov DIGIT PGR tenant integration | Optional; disabled (`false`) by default |

### Frontend (`frontend/.env`)
- `VITE_API_BASE_URL` — Backend URL (`http://127.0.0.1:8000` locally, Render HTTPS URL in production).

## 3. Cloud Deployment Topology
1. **Backend (`render.yaml`):** Deploys Python `3.12.10` (`pip install -r backend/requirements.txt`, including `langgraph`, `dnspython`, `langchain-chroma`, `fastapi`, `pymongo`) -> `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT` with `/health` check.
2. **Frontend (`frontend/vercel.json`):** Builds Vite React PWA (`npm run build` -> `dist`) with SPA rewrite `/(.*) -> /index.html` and PWA service worker (`public/sw.js`, `manifest.webmanifest`) requiring HTTPS for mobile camera & geolocation.
3. **Database & Vector Store:** MongoDB Atlas (`one_click_report`) + Cloudinary + Persistent/Remote ChromaDB (`CHROMA_SERVER_HOST`).

## 4. Documented Free-Tier Hosting Limitations
- Free/hobby Render tiers sleep after inactivity and use **ephemeral local filesystems**: local `./backend/chroma_store` resets across redeploys and background `GmailBackgroundMonitor` pauses when sleeping. Production deployments should use a remote persistent ChromaDB service and always-on worker/cron execution (or Gmail Pub/Sub webhook trigger).
- Public OpenStreetMap Nominatim enforces `1 request/second` max usage (`User-Agent` required); high-volume production traffic should swap in a self-hosted Nominatim container or commercial geocoder behind `gps_service.py`.
