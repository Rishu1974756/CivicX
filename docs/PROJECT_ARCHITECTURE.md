# CivicX — Complete System Architecture

**Project Identity:** CivicX — *"Don't fill a complaint. Just show the problem."*  
CivicX is an independent civic technology platform (not an official government application) built with a React + TypeScript + Vite + Tailwind CSS PWA frontend (`http://localhost:5174`) and a modular Python FastAPI backend (`http://127.0.0.1:8000`).

## 1. End-to-End Architecture Diagram

```text
Citizen (Desktop Sidebar Web / Mobile PWA Web)
   |
Google OAuth 2.0 (PKCE + One-Time Account Linking) / Email + Password (bcrypt + JWT w/ jti revocation)
   |
Citizen Workspace (Overview / Report Issue / My Complaints / Supported Services / Notifications / Profile)
   |
Camera Capture / Upload  +  Browser Geolocation API  +  Reverse Geocoding (OpenStreetMap Nominatim + 1 req/s rate lock)
   |
Image Validation Pipeline (Pillow magic bytes, EXIF GPS extraction, EXIF stripping, >1600px resize, dHash pHash, SHA-256)
   |
Privacy-Preserving Nearby Duplicate Check (MongoDB 2dsphere $nearSphere + sector + perceptual dHash)
   |
Gemini Vision Multimodal Classifier (`backend/app/ai/vision.py`)
   |   - Strict canonical taxonomy (`backend/app/ai/taxonomy.py`: 9 sectors, 24 canonical issues)
   |   - Rejects non-civic images (`is_civic_issue: false`), supports manual fallback if AI unavailable
   |
Deterministic Authority Resolver (`backend/app/authority/authority_resolver.py`)
   |   - Matches GPS/State/District/Municipality + jurisdiction classification + road ownership
   |   - Surfaces ambiguity clarification questions (e.g., municipal street vs State PWD vs NHAI) instead of guessing
   |   - Backed by `government_api_registry/` (28 States, 8 UTs, 5 Central Platforms, 3 Shared Providers)
   |
Authority-Scoped RAG Retrieval (`backend/app/rag/retriever.py`)
   |   - LangChain + HuggingFace `sentence-transformers/all-MiniLM-L6-v2` + ChromaDB (`authority_id` isolated)
   |   - Prompt-injection sanitization on retrieved snippets + explicit missing-doc disclosure
   |
Groq LLM Complaint Drafting (`backend/app/ai/complaint_generator.py`)
   |   - Fact-grounded JSON generation + server-side `validate_prepared_complaint` lock
   |   - Multilingual support (`en`, `hi`, `te`, `ta`, `kn`, `mr`) + deterministic manual fallback
   |
Citizen Review & Mandatory Confirmation Gate (`SubmissionConfirmation.tsx` -> `POST /api/complaints/confirm`)
   |   - Allows text edit, landmark edit, address refinement, category correction, authority switch
   |   - Consent toggles: personal info sharing + photo confirmation; frontend CANNOT override `APP_MODE`
   |
Cloudinary Image Storage (`civicx/demo/`, `civicx/complaints/original/`, `civicx/complaints/resolution/`)
   |
Strict Submission Router (`APP_MODE=demo` vs `APP_MODE=production`)
   |
   +------------------------------------------+------------------------------------------+
   | DEMO MODE (`APP_MODE=demo`)              | PRODUCTION MODE (`APP_MODE=production`)  |
   +------------------------------------------+------------------------------------------+
   | Email Service (`email_service.py`)       | Provider Adapter (`base_adapter.py`)     |
   | Locked strictly to DEMO_RECIPIENT_EMAIL  | - Swachhata API V2.2 (when authorized)   |
   | Gmail API / SMTP TLS + HTML + photo att. | - DIGIT PGR Adapter (when authorized)    |
   | Simulated Reply Runner (`/demo/simulate`) | - Official Portal Handoff (AP CDMA etc.) |
   |                                          |                                          |
   | LangGraph Gmail Tracking Agent           | Independent Gov Status Sync Service      |
   | (`gmail_tracking_agent.py`)              | (`POST /api/tracking/{id}/sync`)         |
   | 5-node StateGraph + Groq extraction      | Deterministic status API parsing         |
   +------------------------------------------+------------------------------------------+
                                              |
                            MongoDB Atlas (`one_click_report`)
                      (26 collections, optimistic versioning, status history)
                                              |
                     Citizen Complaint Timeline & Deduplicated Notifications
                                              |
                     Citizen Resolution Verification ("Has the problem actually been fixed?")
```

## 2. Core Design Principles

1. **No LLM Hallucination in Routing or Tracking:** Authority selection uses deterministic rules and verified adapter metadata; incoming tracking emails run through deterministic filtering, sender/thread verification, and regex anti-hallucination guards before applying updates.
2. **Modular Provider Adapters:** Every government integration (`SwachhataAdapter`, `DigitPgrAdapter`, `ConfigDrivenPortalHandoffAdapter`, `EmailAuthorityAdapter`) implements `BaseAuthorityAdapter` (`backend/app/authority/base_adapter.py`), allowing new state portals or future MCP servers to plug in without touching frontend or AI pipelines.
3. **Strict Demo / Production Isolation:** Live government integrations are never called in Demo Mode (`dispatch_demo_complaint_email` enforces recipient locking), and `ConfirmComplaintRequest` explicitly rejects any client attempt to switch `APP_MODE` with HTTP `403`.
