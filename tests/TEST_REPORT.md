# One Click Report to Authority — Comprehensive Test Report

**Generated:** 2026-12-11
**Overall Automated Suite Status:** **PASS** (109 / 109 automated test cases passed across Python & TypeScript suites, including live isolated MongoDB Atlas verification; Swachhata partner credentials remain environment-gated).

---

## 1. Executive Summary Counts

| Test Suite | Command Executed | Total | Passed | Failed | Skipped | Status |
|---|---|---:|---:|---:|---:|---|
| Root QA Backend Suite (`tests/backend/`) | `pytest tests -v` | 43 | 43 | 0 | 0 | **PASS** |
| Root QA Integration Suite (`tests/integration/`) | `pytest tests -v` | 7 | 7 | 0 | 0 | **PASS** |
| Root QA Security Suite (`tests/security/`) | `pytest tests -v` | 8 | 8 | 0 | 0 | **PASS** |
| Playwright Chrome E2E Suite (`tests/e2e/`) | `pytest tests -v` | 8 | 8 | 0 | 0 | **PASS** |
| Live Isolated MongoDB Atlas Suite (`tests/test_database.py`, `test_auth.py`, `test_complaints.py`) | `pytest tests -v` | 5 | 5 | 0 | 0 | **PASS** |
| Core Backend Unit & API Suite (`backend/tests/`) | `pytest backend/tests -v` | 25 | 25 | 0 | 0 | **PASS** |
| Frontend Vitest + RTL (`frontend/src` + `tests/frontend/`) | `npm test` | 13 | 13 | 0 | 0 | **PASS** |
| **Total Automated Cases** | — | **109** | **109** | **0** | **0** | **PASS** |
| TypeScript + Vite Production Build | `npm run build` | 1 | 1 | 0 | 0 | **PASS** |

---

## 2. Bugs Identified & Fixed During QA Validation

1. **Discarded drafts persisted in repository (`backend/app/api/complaints.py`, `backend/app/database/mongodb.py`):**
   - *Cause:* `DELETE /api/complaints/drafts/{analysis_id}` deleted only the local `.staging/` file while leaving the draft record in MongoDB `analysis_drafts`, allowing a discarded draft to remain confirmable.
   - *Fix:* Added `MongoRepository.delete_analysis_draft()` (and `InMemoryRepository.delete_analysis_draft()`), wired `discard_draft()` to delete the draft document, and verified in `tests/backend/test_complaints.py` that confirming a discarded draft returns `404`.
2. **Whitespace-only `full_name` accepted on registration & profile update (`backend/app/api/auth.py`):**
   - *Cause:* Pydantic `min_length=2` ran on unstripped input (`"   "` passed).
   - *Fix:* Added `@field_validator("full_name")` on `RegisterRequest` and `UpdateProfileRequest` rejecting names with fewer than 2 non-whitespace characters.
3. **Unbounded text overrides on confirmation (`backend/app/api/complaints.py`):**
   - *Cause:* `landmark_override`, `formal_description_override`, and `idempotency_key` lacked `max_length` constraints.
   - *Fix:* Added `max_length` limits (`250`, `4000`, `128`) on `ConfirmComplaintRequest`.
4. **Native HTML5 tooltips intercepting React validation errors (`frontend/src/pages/AuthPage.tsx`, `ProfilePage.tsx`):**
   - *Cause:* Forms omitted `noValidate`, preventing visible custom inline validation alerts when fields were blank or invalid, and lacked `role="alert"`.
   - *Fix:* Added `noValidate`, `role="alert"` banners, and explicit client-side validation checks on login, registration, and profile editing.
5. **Silent failure & missing image-error fallback (`frontend/src/pages/HomePage.tsx`, `ComplaintDetailPage.tsx`):**
   - *Cause:* `HomePage` silently ignored failed authority/sector fetches and `ComplaintDetailPage` lacked an `onError` fallback when an evidence URL failed to load.
   - *Fix:* Added loading/alert states to `HomePage` and `onError` broken-image fallback to `ComplaintDetailPage`.
6. **Cross-directory `tests.conftest` & Vite `fs.allow` import issues (`backend/tests/`, `frontend/vite.config.ts`):**
   - *Cause:* Running `pytest backend/tests` from root collided with `tests/conftest.py`, and Vite blocked importing test modules outside `frontend/`.
   - *Fix:* Isolated `backend/tests/backend_helpers.py` (`pythonpath = . tests`) and added `server.fs.allow` + module aliases in `frontend/vite.config.ts`.
7. **Infinite render loop in isolated `ProtectedRoute` unit test (`tests/frontend/components/NavbarAndBadges.test.tsx`):**
   - *Cause:* Rendering `<ProtectedRoute>` outside `<Routes>` caused `<Navigate to="/login">` to loop without switching routes.
   - *Fix:* Wrapped `<ProtectedRoute>` in `<Routes>` with explicit `/protected` and `/login` routes.

---

## 3. Detailed Module & Page Coverage

### A. Backend & AI / RAG / Authority Modules (`tests/backend/`) — 43/43 PASS
| Module | Cases | Status | Verified Coverage |
|---|---:|---|---|
| `test_auth.py` | 4 | **PASS** | Register, duplicate conflict `409`, validation errors, login, generic `401` error, expired/invalid JWT, DB outage `502` |
| `test_users.py` | 3 | **PASS** | `/api/auth/me`, profile updates, whitespace/mobile validation, deleted user `401`, DB outage `502` |
| `test_complaints.py` | 3 | **PASS** | Empty list, unauthorized `401`, corrupt image `422`, `(0, 0)` & wrong-type coords, Nominatim timeout `504`, draft reselect/discard, overrides, cross-user `404` |
| `test_gemini.py` | 11 | **PASS** | 9 civic sectors (`garbage`, `drainage_sewerage`, `roads`, `public_toilets`, `water_supply`, `street_lighting`, `electricity`, `environment`), unrelated/blurry/hallucinated outputs, `503`/`429` retries, empty response, missing key |
| `test_groq.py` | 2 | **PASS** | Deterministic preservation of verified GPS/category/address even when mock LLM tries overriding, RAG context injection, missing key, malformed JSON, incomplete fields |
| `test_rag.py` | 2 | **PASS** | `Integrate_With_Swachhata_App_V2.2.pdf` ingestion/metadata, strict `authority_id` isolation, missing authority docs, irrelevant query handling, incremental file ingestion, `/api/authorities/{id}/guidelines` |
| `test_gps.py` | 3 | **PASS** | Bounds (`-90..90`, `-180..180`, `(0,0)`, `NaN`, `Inf`), optional `gps_accuracy=None`, Nominatim parsing & caching, timeout/invalid JSON |
| `test_authority_resolver.py` | 4 | **PASS** | Swachhata vs AP CDMA vs CPGRAMS deterministic routing, dynamic new sector/city config adapter, empty registry `404`, `/api/authorities`, `/api/authorities/sectors`, `/api/authorities/resolve` |
| `test_authority_adapters.py` | 8 | **PASS** | Swachhata 20-category mapping, query param formatting, `201` `generic_id`, `422`/`500` retry, missing credentials, `/getComplaints` status sync (`1/3/4/6`), network failure, AP CDMA portal handoff |
| `test_image_storage.py` | 2 | **PASS** | JPEG/PNG/WEBP magic-byte verification, HTML/GIF/tiny rejection, Cloudinary SHA-1 signature, `502` retry, timeout, missing credentials |
| `test_tracking.py` | 1 | **PASS** | `GET /api/tracking/{id}` & `POST /api/tracking/{id}/sync` across `Assigned -> Resolved`, unauthorized & cross-user `404` |

### B. Integration & Security Suites (`tests/integration/`, `tests/security/`) — 15/15 PASS
| Module | Cases | Status | Verified Coverage |
|---|---:|---|---|
| `test_registration_flow.py` | 1 | **PASS** | First-time registration validation -> normalization -> JWT -> duplicate `409` |
| `test_login_flow.py` | 1 | **PASS** | Wrong password -> login history -> profile update -> logout blocking protected endpoints |
| `test_complaint_flow.py` | 2 | **PASS** | `No` discard vs `Yes` confirm, multi-complaint user (Swachhata + AP CDMA), user isolation, DB failure `502` |
| `test_submission_flow.py` | 3 | **PASS** | Cloudinary upload failure blocks Swachhata call, Swachhata failure preserves `image_url`, portal handoff succeeds without Cloudinary |
| `test_auth_security.py` | 2 | **PASS** | `bcrypt` unique salts, zero `password_hash` exposure, tampered/`alg=none`/Basic auth rejection |
| `test_input_validation.py` | 2 | **PASS** | NoSQL operator injection (`$ne`/`$gt`/`$regex`) blocked `422`, spoofed `<script>` `.jpg` & tiny PNG rejected `422` |
| `test_api_security.py` | 4 | **PASS** | `/health` zero secret leakage, `SecretRedactionFilter` masking `access_key`/`apiKey`/Mongo passwords, cross-user isolation, duplicate complaint `409`, zero backend secrets in `frontend/src/` |

### C. Frontend Pages, Components & User Flows (Vitest + RTL) — 13/13 PASS
| File | Cases | Status | Verified Coverage |
|---|---:|---|---|
| `frontend/src/App.test.tsx` | 3 | **PASS** | Home catalog, Login -> GPS + Photo Analyze -> Authority Switch -> Portal Handoff -> Detail Sync, My Complaints filter & Profile update |
| `tests/frontend/components/NavbarAndBadges.test.tsx` | 3 | **PASS** | Status/severity/method badges, guest Navbar & mobile menu drawer, `ProtectedRoute` redirect |
| `tests/frontend/pages/PagesCoverage.test.tsx` | 5 | **PASS** | Home error fallback, Register empty/short/mismatch validation, My Complaints empty state, Detail broken image `onError` fallback, Profile blank name validation |
| `tests/frontend/user_flows/CitizenFlows.test.tsx` | 2 | **PASS** | Geolocation denied manual fallback + `No — Retake / Discard`, webcam camera permission denial alert |

### D. Browser & Responsive E2E Tests (Playwright Real Google Chrome) — 8/8 PASS
Tested against real running Uvicorn FastAPI + Vite React dev server (`tests/e2e/`), asserting **0 uncaught `pageerror`s and 0 unexpected console errors**:

| Test Case | Viewport / Permissions | Status |
|---|---|---|
| `test_home_page_loads_catalog_and_navigation` | Desktop `1280x800` | **PASS** |
| `test_signup_validation_login_and_logout_protection` | Desktop `1280x800` | **PASS** |
| `test_complete_report_flow_gps_granted_no_yes_and_portal_handoff` | Desktop `1280x800`, Geolocation Granted | **PASS** |
| `test_report_flow_gps_denied_uses_manual_fallback_and_portal_handoff` | Desktop `1280x800`, Geolocation Denied | **PASS** |
| `test_my_complaints_empty_populated_and_profile_settings_e2e` | Desktop `1280x800`, Geolocation Granted | **PASS** |
| `test_responsive_layout_and_navigation[desktop]` | `1440x900` (no horizontal overflow) | **PASS** |
| `test_responsive_layout_and_navigation[tablet]` | `768x1024` (no horizontal overflow) | **PASS** |
| `test_responsive_layout_and_navigation[mobile]` | `390x844` (hamburger drawer, no overflow) | **PASS** |

---

## 4. Live External Service & Credential Status

| Service / Feature | Live Status | Notes |
|---|---|---|
| Gemini Vision (`GEMINI_API_KEY`) | **PASS** | Live-verified earlier on `test.jpg` (`open_manhole_or_drain`, `HIGH`, `0.98`). Automated suites mock Gemini to avoid quota variance. |
| Groq LLM (`GROQ_API_KEY`) | **PASS** | Live-verified earlier generating structured complaint JSON (`225` chars, `VALIDATED: True`). |
| OpenStreetMap Nominatim Geocoding | **PASS** | Live-verified resolving Vijayawada coordinates into structured `city`/`state`/`postcode`. |
| HuggingFace `all-MiniLM-L6-v2` + ChromaDB | **PASS** | Live-verified embedding `Integrate_With_Swachhata_App_V2.2.pdf` and retrieving 4 chunks via `/api/authorities/swachhata_mohua/guidelines`. |
| MongoDB Atlas (`MONGODB_URI`) | **PASS** | Live Atlas connection (`ping`), TLS (`certifi`), partial unique index creation alongside legacy docs, R/W probe, isolated user registration/login, and complaint CRUD verified via `/health?verify_rw=true` and `tests/test_database.py`, `test_auth.py`, `test_complaints.py`. |
| Cloudinary Storage (`CLOUDINARY_*`) | **CONFIGURED** | Credentials detected (`cloudinary_configured: True` on `/health`); automated upload signing & retry tests run via mocks. |
| Swachhata Live API (`SWACHHATA_*`) | **BLOCKED** | Partner `SWACHHATA_VENDOR_NAME` / `SWACHHATA_ACCESS_KEY` absent in `.env` (and real government endpoints must never receive fake test complaints). Full formatting, submission, error handling, and `/getComplaints` status sync verified via mocks. |
