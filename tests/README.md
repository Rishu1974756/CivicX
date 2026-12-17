# CivicX — Automated QA & Testing Suite

## Structure

- `tests/backend/` — Unit and API endpoint tests for auth, users, complaints, Gemini Vision, Groq drafting, LangChain/ChromaDB RAG, GPS/reverse geocoding, Authority Resolver, Authority Adapters, Cloudinary image validation/upload, and status tracking.
- `tests/integration/` — Multi-step workflow tests covering registration, login/logout, complaint analysis/confirmation (`Yes` and `No`), and submission/failure paths.
- `tests/security/` — Password hashing, JWT tampering/expiration, cross-user data isolation, duplicate complaint protection, NoSQL/XSS/upload validation, secret redaction, and frontend bundle secret checks.
- `tests/frontend/` — Vitest + React Testing Library tests organized into `components/`, `pages/`, and `user_flows/`.
- `tests/e2e/` — Playwright real Google Chrome end-to-end tests across desktop (`1440x900`), tablet (`768x1024`), and mobile (`390x844`) viewports, testing real navigation, geolocation grant/deny, image upload, confirmation flows, complaint tracking, profile settings, and console/page error checks.

## Commands

```powershell
# All Python tests (backend + integration + security + Playwright E2E)
.\.venv\Scripts\python.exe -m pytest tests -v

# Backend + Integration + Security only
.\.venv\Scripts\python.exe -m pytest tests/backend tests/integration tests/security -v

# Playwright E2E only
.\.venv\Scripts\python.exe -m pytest tests/e2e -v

# Frontend Vitest suite (includes frontend/src and tests/frontend)
cd frontend
npm test
npm run build
```
