# CivicX — Per-User Gmail OAuth Setup, Deployment & Privacy Compliance Guide

CivicX uses a **per-user Gmail OAuth 2.0** architecture so every citizen sends approved civic complaints from their own authorized Gmail account and receives authority replies in their own Gmail thread—without any centralized SMTP password or shared global service inbox.

## 1. Two Separate Google OAuth Clients

Per security & Google OAuth least-privilege design, CivicX maintains **two distinct Google OAuth 2.0 clients**:

| Purpose | Env Variables | Scopes | Callback URL |
|---|---|---|---|
| **Citizen Sign-In ("Continue with Google")** | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | `openid`, `email`, `profile` | `http://localhost:5174/auth/google/callback` (Frontend) |
| **Per-User Gmail Submission & Thread Tracking** | `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REDIRECT_URI` | `https://www.googleapis.com/auth/gmail.send`, `https://www.googleapis.com/auth/gmail.readonly`, `openid`, `userinfo.email` | `http://localhost:8000/api/auth/gmail/callback` (Backend) |

Signing in with Google **never** automatically requests Gmail access. Citizens explicitly opt in via **Connect Gmail** in **Profile** or during complaint confirmation.

## 2. Exact Callback Routes

- **Backend OAuth Routes (`backend/app/api/auth.py`):**
  - `GET /api/auth/gmail/url?next=/profile` — generates PKCE (`S256`) + signed short-lived CSRF `state` JWT bound to `user_id`.
  - `GET /api/auth/gmail/callback` — validates signed CSRF `state` and PKCE `code_verifier`, exchanges code for tokens, enforces both `gmail.send` and `gmail.readonly` scopes, verifies Google-login identity match for Google-primary accounts, encrypts OAuth tokens using Fernet (`GMAIL_TOKEN_ENCRYPTION_KEY`), stores `gmail_connections` in MongoDB, and redirects `302` back to `${FRONTEND_URL}/profile?gmail=connected` (or `/report?gmail=connected`).
  - `GET /api/auth/gmail/status` — returns non-secret connection metadata.
  - `POST /api/auth/gmail/disconnect` — revokes Google OAuth token best-effort (`https://oauth2.googleapis.com/revoke`) and permanently deletes encrypted tokens from MongoDB.
  - `DELETE /api/auth/account` — revokes active JWT & Gmail tokens and permanently deletes the citizen's account & personal records.

- **Localhost OAuth Redirect URI:**
  ```text
  http://localhost:8000/api/auth/gmail/callback
  ```
- **Render Production/Demo Backend OAuth Redirect URI:**
  ```text
  https://<your-render-backend-service>.onrender.com/api/auth/gmail/callback
  ```

## 3. Google Cloud Console Setup Instructions

1. Open [Google Cloud Console](https://console.cloud.google.com/) and select your CivicX project.
2. Enable **Gmail API** (`APIs & Services -> Library -> Gmail API -> Enable`).
3. Configure **OAuth Consent Screen**:
   - App name: `CivicX`
   - User support email & developer contact: your project email
   - Scopes: add `.../auth/gmail.send`, `.../auth/gmail.readonly`, `openid`, `.../auth/userinfo.email`
   - While in **Testing** publishing status (ideal for college / hackathon demos), add the citizen Gmail test accounts under **Test users** (remember: if using `rishu1974756@gmail.com` as `DEMO_RECIPIENT_EMAIL`, sign in & connect a *different* test citizen Gmail account to demo sending complaints cleanly).
4. Create **Credentials -> Create Credentials -> OAuth client ID -> Web application**:
   - Name: `CivicX Per-User Gmail Client`
   - **Authorized JavaScript origins:**
     - `http://localhost:5174`
     - `https://<your-frontend-domain>`
   - **Authorized redirect URIs:**
     - `http://localhost:8000/api/auth/gmail/callback`
     - `https://<your-render-backend-service>.onrender.com/api/auth/gmail/callback`
5. Copy the generated Client ID and Client Secret into `.env` (or Render Environment Variables):
   - `GMAIL_CLIENT_ID=...`
   - `GMAIL_CLIENT_SECRET=...`
   - `GMAIL_REDIRECT_URI=http://localhost:8000/api/auth/gmail/callback` (or your Render URL on Render)
   - `GMAIL_TOKEN_ENCRYPTION_KEY=<generated 32-byte URL-safe Fernet key>`

## 4. Google API Services User Data Policy & AI Data-Handling Evaluation

- **Limited Use & Explicit Consent:** CivicX displays the exact `gmail.send` + `gmail.readonly` permissions on the Profile and Confirmation screens before authorizing, requests `access_type=offline`, and lets citizens disconnect/revoke or delete their account at any time.
- **No Unrelated Email Scanning:** The multi-user LangGraph agent queries **strictly active complaint `gmail_thread_id` threads** (`GET /gmail/v1/users/me/threads/{thread_id}`). Citizens with zero active email-tracked complaints are skipped completely, and general personal emails/newsletters are never fetched.
- **No AI Model Training:** CivicX does not use Gmail content to train models, build ad profiles, or share inbox data with third parties.
- **Groq / External LLM Data-Handling Evaluation & Safeguard:** Sending incoming reply text from complaint threads to Groq (`groq.com` API) for structured progress classification is permissible **only** when the citizen is informed during explicit consent and under provider API terms enforcing zero data retention / no training on API inputs. Before public multi-user production launch, confirm Zero Data Retention (ZDR) is enabled on the Groq Cloud organization settings; otherwise replace `analyze_email_with_groq` in `backend/app/agents/gmail_tracking_agent.py` with deterministic keyword/regex classification so zero email text leaves the CivicX backend.
- **Public Verification & CASA Security Assessment Requirements:** Because `gmail.send` and `gmail.readonly` are **Restricted** Google OAuth scopes, public rollout beyond 100 Cloud Consent "Testing" users requires:
  1. Official Google OAuth App Verification (domain ownership verified + homepage + privacy policy explaining Gmail Limited Use compliance + YouTube demo video of the OAuth consent screen).
  2. Independent **CASA (Cloud Application Security Assessment) Tier 2 / Tier 3** security audit (including encryption at rest, token handling, and scope minimization) conducted by a Google-approved lab.
