# CivicX

**"Don't fill a complaint. Just show the problem."**

A modular, citizen-facing civic issue reporting platform built with **FastAPI**, **React + TypeScript + Tailwind CSS**, **Gemini Vision**, **Groq**, **LangChain + ChromaDB + HuggingFace RAG**, **MongoDB Atlas**, and **Cloudinary**.

## Architecture Overview

- **`backend/`**: FastAPI REST API, JWT + bcrypt auth, magic-byte image validation, Nominatim structured reverse geocoding, authority-independent Gemini Vision taxonomy, deterministic `AuthorityResolver` + pluggable `AuthorityAdapter` registry (`Swachhata`, `AP CDMA`, `CPGRAMS`, plus drop-in JSON configs in `backend/app/authority/adapters/future_authorities/`), and authority-isolated ChromaDB RAG (`backend/app/rag/`).
- **`frontend/`**: React + Vite + TypeScript + Tailwind CSS + React Router citizen application covering all 12 workflow screens (Home, Login/Register, Camera/Upload + Auto GPS + AI Preview + Confirmation + Submission Result, My Complaints, Complaint Details & Status Sync, Profile & Login History).
- **`data/knowledge/`**: Official government documentation ingested into ChromaDB (`Integrate_With_Swachhata_App_V2.2.pdf`, citizen portal handoff guides).

## Quick Start (Local Development)

### 1. Environment Configuration
Copy `.env.example` to `.env` in the repository root and set valid credentials (never commit `.env`).

### 2. Run FastAPI Backend
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

### 3. Run React Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5174`. Vite (`strictPort: true`) proxies `/api` and `/health` requests automatically to `http://127.0.0.1:8000` (Swagger docs at `http://127.0.0.1:8000/docs`).

Or use the isolated startup scripts from the CivicX project root:
```powershell
.\start_civicx.ps1
```

## Adding a New Authority or Sector

1. **Drop-in Portal Handoff Authority (No code changes):** Add `<authority_id>.json` under `backend/app/authority/adapters/future_authorities/` matching `AuthorityMetadata` schema.
2. **Custom API Integration:** Create `backend/app/authority/adapters/<authority_id>/adapter.py` subclassing `AuthorityAdapter` and register it in `build_default_registry()`.
3. **Add Official Documents to RAG:** Add PDF/Markdown documentation to `data/knowledge/` and ingest via `ChromaKnowledgeBase.ingest_file(...)` with `authority_id` metadata.
