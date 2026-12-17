# CivicX — Security & Privacy Audit Report

## 1. Authentication, Separate OAuth & Token Security
- **Password Hashing:** `bcrypt` with unique per-user salts (`backend/app/core/security.py`). Password hashes are stripped from every user projection (`_to_user_response`).
- **JWT Hardening & Server-Side Logout:** HS256 JWTs include unique `jti`, `iat`, `exp`, and `type` claims verified against `revoked_tokens`. Deleted or deactivated accounts are rejected immediately (`401`).
- **Google OAuth 2.0 Sign-In & Explicit Account Linking:** Uses PKCE (`S256`) + signed state JWT (`backend/app/core/google_oauth.py`), requesting ONLY `openid email profile`. Never auto-links accounts merely by matching email addresses (`link_token` + password proof required).
- **Separate Per-User Gmail OAuth Client:** Uses distinct `GMAIL_CLIENT_ID` / `GMAIL_CLIENT_SECRET` / `GMAIL_REDIRECT_URI` with PKCE (`S256`), signed `uid`-bound CSRF `state`, `access_type=offline`, and minimal scopes (`gmail.send`, `gmail.readonly`, `openid`, `userinfo.email`).
- **At-Rest Token Encryption:** Access and refresh tokens in MongoDB `gmail_connections` are encrypted with `Fernet` (`AES-128-CBC + HMAC-SHA256`) via `GMAIL_TOKEN_ENCRYPTION_KEY`. Tokens are NEVER returned to the frontend, complaint documents, logs, or LLM prompts.
- **No Password/App-Password Collection & Self-Service Revocation:** CivicX never asks citizens for Gmail passwords or app passwords. Citizens can disconnect/revoke Gmail tokens (`/api/auth/gmail/disconnect`) or permanently delete their account and all stored tokens (`/api/auth/account`).

## 2. Authorization, Cross-User Isolation & Anti-Abuse Controls
- **Strict Tenant Isolation:** Every complaint, image metadata lookup, timeline, feedback, notification, and `gmail_connections` record filters strictly by `user_id == current_user["id"]`.
- **Cross-User Gmail Thread Isolation:** Every message fetched by `gmail_tracking_agent.py` is bound to `msg.owner_user_id`. In `node_match_complaint`, any complaint reference (`CIVICX-...`, thread ID, ticket ID) belonging to a different user is deterministically discarded (`user_id == owner_user_id` guard).
- **Inbox Privacy (Thread-Scoped Only):** The multi-user agent queries **only active email-tracked complaint `gmail_thread_id` threads**. Citizens without active tracked complaints are never polled, and unrelated personal emails are never retrieved or sent to AI models.
- **Google User Data Policy & AI Data Handling:** Compliant with Google Limited Use principles (explicit consent, complaint-only use, zero ad/model-training use, minimal retention, revocation & deletion). See [GMAIL_OAUTH_SETUP.md](./GMAIL_OAUTH_SETUP.md) for Groq ZDR / deterministic extraction deployment guidance.
- **Demo/Production & Demo-Sender Boundary:** `APP_MODE` cannot be overridden by the frontend (`403`). In Demo Mode, recipients are strictly restricted to `DEMO_RECIPIENT_EMAIL` (`rishu1974756@gmail.com`)—never real government addresses in `To`/`Cc`/`Bcc`—and sending a complaint where citizen Gmail matches `DEMO_RECIPIENT_EMAIL` is blocked (`422`).

## 3. Input Validation, Storage & Injection Defenses
- **NoSQL Injection Prevention:** Strict Pydantic v2 field validation and explicit string serialization prevent `$ne`/`$gt`/`$regex` operator injection.
- **File & Image Security:** `image_utils.py` checks raw magic bytes (`JPEG`, `PNG`, `WEBP` only), validates dimensions & 10 MB size limit, and **strips all EXIF metadata**.
- **Email Security (`email_service.py`):** Blocks CR/LF header injection, HTML-escapes all interpolated fields, uses actual connected citizen `gmail_email` as `From`/`Reply-To` (zero spoofing), and enforces attachments & TLS bounds.
- **Agent Prompt-Injection & Hallucination Shield (`gmail_tracking_agent.py` & `rag/retriever.py`):**
  - Inbound emails are treated as untrusted external text, filtered by prompt-injection regexes, and checked against `DEMO_APPROVED_REPLY_SENDERS` (Demo Mode) or authority domains + SPF/DKIM/DMARC (Production Mode).
  - Suspicious, spoofed, or ambiguous emails NEVER mutate status automatically (`queued_for_review`).
  - LLM-extracted ticket IDs, percentages, and completion dates must appear verbatim in the email body or are stripped cleanly.

## 4. Infrastructure & Frontend Hygiene
- **Secret Redaction (`backend/app/core/exceptions.py`):** `SecretRedactionFilter` masks API keys, refresh tokens, encryption keys, and MongoDB URIs across logs and JSON error payloads.
- **PWA Cache Hygiene (`frontend/public/sw.js`):** Service worker bypasses `/api/*`, `/health`, and any `Authorization` requests.
