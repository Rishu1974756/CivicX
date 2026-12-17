# CivicX — Live Hackathon Demonstration Guide

Follow this sequence to present CivicX end-to-end using **per-user Gmail API delivery** cleanly separated from the simulated Demo Authority (`rishu1974756@gmail.com`).

## 1. Pre-Demo Environment Check
1. Ensure `.env` has valid `MONGODB_URI`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `CLOUDINARY_*` credentials.
2. Verify `.env` Demo Authority & Per-User Gmail settings:
   ```env
   APP_MODE=demo
   FAST_DEMO_MODE=true
   EMAIL_DISPATCH_ENABLED=true
   EMAIL_PROVIDER=gmail_api
   DEMO_RECIPIENT_EMAIL=rishu1974756@gmail.com
   DEMO_APPROVED_REPLY_SENDERS=rishu1974756@gmail.com
   GMAIL_CLIENT_ID=<your-separate-gmail-oauth-client-id>
   GMAIL_CLIENT_SECRET=<your-separate-gmail-oauth-client-secret>
   GMAIL_REDIRECT_URI=http://localhost:8000/api/auth/gmail/callback
   GMAIL_POLL_INTERVAL_SECONDS=10
   GMAIL_MONITORING_ENABLED=true
   GMAIL_TOKEN_ENCRYPTION_KEY=<fernet-key>
   ```
   *(See [GMAIL_OAUTH_SETUP.md](./GMAIL_OAUTH_SETUP.md) for Google Cloud Console setup.)*
3. **Use two distinct Gmail accounts for a realistic live demo:**
   - **Citizen Gmail Account** (e.g., `citizen.demo@gmail.com`): logs into CivicX and authorizes **Connect Gmail** (`gmail.send` + `gmail.readonly`).
   - **Demo Authority Inbox** (`rishu1974756@gmail.com`): acts strictly as the simulated municipal department inbox receiving complaints and sending replies. CivicX explicitly blocks sending a demo complaint if the citizen connects `rishu1974756@gmail.com` as their own sender.
4. Launch CivicX:
   ```powershell
   .\start_civicx.ps1
   ```
   - Frontend PWA: `http://localhost:5174`
   - Backend Swagger UI & Health: `http://127.0.0.1:8000/docs`, `http://127.0.0.1:8000/health`

## 2. Live Demonstration Walkthrough
1. **Home & Citizen Auth (`/` -> `/login`):** Authenticate as the citizen via Google Sign-In or email/password. Notice Google Sign-In asks ONLY `openid email profile`, never Gmail permissions.
2. **Connect Gmail (`/profile`):** Open **Profile -> Gmail Submission & Auto-Tracking**, click **Connect Gmail**, grant `gmail.send` and `gmail.readonly`, and show the connected citizen sender address badge (`Connected`) + privacy disclosures.
3. **Capture Photo & GPS (`/report`):** Upload/capture an issue photo (`civic-road-demo.jpg`) and acquire GPS coordinates. Show client EXIF stripping + compressed AI image optimization (`FAST_DEMO_MODE=true`).
4. **AI Analysis + Resolver + RAG + Groq Review (Step 3 Review):**
   - Point out Gemini Vision classification, Universal Authority Resolver jurisdiction selection, grounded ChromaDB RAG policy chunks, and Groq complaint draft.
   - Review the **Demonstration Dispatch Card** showing:
     - `From (Your Connected Gmail)`: Citizen's Gmail address
     - `Intended Government Authority`: Real resolved department (e.g., AP CDMA / Swachhata)
     - `Actual Demo Recipient`: `rishu1974756@gmail.com`
5. **Confirm & Submit (`POST /api/complaints/confirm`):** Click **Yes — Confirm & Submit**. CivicX uploads the photo to Cloudinary and calls Gmail API `users.messages.send` using the **citizen's own Gmail OAuth token**, saving the `gmail_thread_id` and `CIVICX-...` reference.
6. **Live Authority Reply -> Auto Tracking:**
   - Open `rishu1974756@gmail.com` (the Demo Authority inbox) -> inspect the real formatted complaint email with attached photo and map links -> click **Reply** (e.g., *"Inspection completed and repair work started. Expected completion 2026-12-25. Work progress 40%."*).
   - Return to CivicX Dashboard / Complaint Details: within `10 seconds` (or immediately on clicking **Check for Updates**), the multi-user LangGraph agent polls ONLY that complaint's Gmail thread in the citizen's Gmail, extracts the structured update via Groq, verifies evidence & sender against `DEMO_APPROVED_REPLY_SENDERS`, and updates the live timeline and notifications!
7. **Resolution Verification & Disconnection:** Demonstrate citizen resolution verification on `/complaints/:id` and show **Disconnect Gmail** / **Delete Account** token revocation on `/profile`.
