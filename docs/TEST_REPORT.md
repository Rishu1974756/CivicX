# CivicX — Comprehensive Automated Verification Report

**Overall Automated Status:** **188 / 188 automated test cases PASSED** (`0` failed, `0` skipped), plus passing TypeScript + Vite production build (`19.08s`).

---

## 1. Automated Test Suite Summary (Post-Final-Edit Runs)

| Test Suite | Command Executed | Passed | Failed | Skipped | Duration |
|---|---|---:|---:|---:|---:|
| **Backend Unit, Integration, Authority, Agent & Security** (`backend/tests`, `tests/backend`, `tests/integration`, `tests/security`) | `.venv\Scripts\python.exe -m pytest backend/tests tests/backend tests/integration tests/security --tb=short` | **121** | 0 | 0 | `253.93s` |
| **Live Isolated MongoDB Atlas Verification** (`tests/test_auth.py`, `tests/test_complaints.py`, `tests/test_database.py`) | `.venv\Scripts\python.exe -m pytest tests/test_auth.py tests/test_complaints.py tests/test_database.py --tb=short` | **7** | 0 | 0 | `136.01s` |
| **Playwright Chrome End-to-End & Responsive Viewports** (`tests/e2e/`) | `.venv\Scripts\python.exe -m pytest tests/e2e --tb=short` | **23** | 0 | 0 | `230.55s` |
| **Frontend Vitest + React Testing Library** (`frontend/src`, `tests/frontend/`) | `npm test --prefix frontend -- --run` | **37** *(9 files)* | 0 | 0 | `31.83s` |
| **Total Automated Cases** | — | **188** | **0** | **0** | — |
| **Frontend TypeScript + Vite Production Build** | `npm run build --prefix frontend` | **PASS** | 0 | 0 | `19.08s` |

> **Scope Note:** Automated Python API (`121`) and Playwright E2E (`23`) suites isolate external Google Gmail OAuth, SMTP, Gemini, Groq, Swachhata, and Cloudinary HTTP boundaries via unit/integration mocks/fakes so automated CI never sends live emails or submits official government complaints. Live MongoDB Atlas (`7` tests) creates and cleans up temporary isolated `one_click_report_test_*` databases on Atlas.

---

## 2. Per-User Gmail Submission & Thread-Tracking Coverage (`tests/backend/test_per_user_gmail.py` + Updated Suites)

- **Separate Gmail OAuth Flow & Encryption (`test_gmail_oauth_url_callback_encryption_denial_and_disconnect`):**
  - `GET /api/auth/gmail/url` binds signed CSRF `state` + `uid` + PKCE (`S256`) using `GMAIL_CLIENT_ID` and `http://localhost:8000/api/auth/gmail/callback` (`offline` access).
  - Tampered CSRF state returns `401`; `error=access_denied` redirects cleanly with `gmail=denied`; missing `gmail.send` or `gmail.readonly` scopes are rejected (`401`).
  - Access and refresh tokens stored in `gmail_connections` are Fernet-encrypted (`decrypt_oauth_token` round-trips cleanly) and never exposed in API JSON or complaints.
  - `POST /api/auth/gmail/disconnect` calls Google token revocation best-effort and removes encrypted tokens from DB.
- **Google Sign-In Identity Check (`test_google_login_identity_matching_enforced_on_gmail_connect`):**
  - Google-primary users must authorize their matching signed-in Google email (`401` on mismatch); local email/password users can connect any authorized Gmail sender.
- **Expired & Revoked Token Refresh (`test_expired_and_revoked_access_token_refresh`, `test_gmail_agent_handles_revoked_token_gracefully`):**
  - Expired access tokens refresh via `refresh_user_access_token` and persist re-encrypted updated tokens; `invalid_grant` marks `connection_status="revoked"` and scrubs secret error details.
- **Demo Authority Guard, Pre-Upload Gmail Validation & Centralized SMTP Removal (`test_demo_dispatch_uses_citizen_gmail_blocks_central_smtp_and_demo_self_send`):**
  - Disconnecting centralized SMTP for citizen complaint submission (`ValidationError` / `GMAIL_NOT_CONNECTED` before Cloudinary upload).
  - Rejecting complaint sends if citizen's connected Gmail equals `DEMO_RECIPIENT_EMAIL` (`rishu1974756@gmail.com`) or attempts overriding recipient to an external `.gov.in` inbox in Demo Mode.
  - Sending valid complaint MIME packet (`From: ... <citizen_gmail>`, `To: rishu1974756@gmail.com`, photo attachment, OSM & Google Maps URLs, submission timestamp).
- **Multi-User Agentic Thread Tracking, Cross-User Isolation & Account Deletion (`test_multi_user_send_thread_tracking_cross_user_isolation_and_account_delete`):**
  - Polls **strictly active complaint threads** (`gmail_thread_id`) for citizens with non-terminal tracked complaints; skips idle citizens with `0` active complaints and excludes general personal inbox emails.
  - Skips citizen's own outbound message inside a fetched thread.
  - Enforces `comp.user_id == msg.owner_user_id`, blocking spoofed senders, prompt-injection payloads, and cross-user reference spoofing while updating the valid citizen complaint status and serving updated results via API.
  - `DELETE /api/auth/account` revokes active JWT (`401` on `/me`), revokes Gmail tokens, and deletes the citizen's records while preserving other citizens.
- **Production API Compatibility (`test_production_direct_api_preserves_submission_without_gmail`):**
  - Citizens in `APP_MODE=production` can still submit directly via configured government APIs (`SwachhataAdapter`) without Gmail authorization.
- **Frontend Citizen UI (`tests/frontend/user_flows/UpgradedFeatures.test.tsx`):**
  - `SubmissionConfirmation` shows `Not connected yet` + `Connect Gmail` button and disables submission when Gmail is missing in Demo email mode, then shows `citizen.sender@gmail.com` and enables submission once connected.
  - `ProfilePage` renders `Gmail Submission & Auto-Tracking`, scopes (`gmail.send`, `gmail.readonly`), and `Disconnect Gmail`.
