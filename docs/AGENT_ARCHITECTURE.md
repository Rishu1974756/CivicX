# CivicX — Agentic AI Tracking Architecture (Multi-User LangGraph + Gmail Threads)

CivicX implements a controlled, stateful 5-node **LangGraph** workflow (`backend/app/agents/gmail_tracking_agent.py`) backed by per-user `GmailService` OAuth credentials (`backend/app/services/gmail_service.py`) to monitor **only active civic complaint Gmail threads** in citizens' authorized accounts (never scanning personal unrelated emails, and never using a global service Gmail password).

## 1. Compiled LangGraph Workflow (`StateGraph`)

```text
[1. fetch_messages] (Per-User Thread-Scoped)
   - Queries repo.list_active_email_tracked_complaints(user_id=target_user_id)
   - Skips all citizens with ZERO active email-tracked complaints
   - Decrypts & refreshes citizen OAuth tokens via GmailService.refresh_user_access_token()
   - Fetches ONLY known complaint threads (`GET /gmail/v1/users/me/threads/{thread_id}`)
   - Skips already-processed message IDs and skips citizen's own outbound sent emails
   - Stamps owner_user_id + updates per-user last_sync_at & backoff_until on transient errors
        |
[2. filter_relevant]
   - Deterministic pre-filter BEFORE any Groq LLM call
   - Passes ONLY messages matching active complaint thread ID, RFC In-Reply-To/References,
     exact CIVICX-/OCR- reference regex, or tracked official ticket IDs
        |
[3. match_complaint] (Cross-User Isolated)
   - 4-tier correlation: Thread ID -> RFC Reply Headers -> Exact CivicX Ref -> Verified Official ID
   - Enforces strict ownership: candidate complaint user_id MUST equal msg.owner_user_id
   - Ambiguous multi-complaint matches (>1 candidate) are NEVER auto-applied -> queued for review
        |
[4. security_and_analyze]
   - Untrusted external data handling + prompt-injection regex/heuristic detection
   - Sender validation:
       * Demo Mode: strictly checks DEMO_APPROVED_REPLY_SENDERS / DEMO_RECIPIENT_EMAIL
         (e.g., rishu1974756@gmail.com) or internal is_simulated_demo trigger
       * Production Mode: verifies authority domain / .gov.in / .nic.in + SPF/DKIM/DMARC fail blocks
   - Calls Groq (`analyze_email_with_groq`) with Pydantic `EmailAnalysisResult` validation
   - Anti-hallucination guard strips fabricated percentages, official ticket IDs, or ETAs
        |
[5. apply_or_queue]
   - Suspicious, spoofed, ambiguous, or unknown updates -> queued_for_review + Citizen Alert
   - Validated updates -> Out-of-order rank protection (_LIFECYCLE_ORDER blocks regressions)
   - Atomically updates MongoDB complaints, email_messages, email_threads, status_history,
     deduplicated notifications, and agent_runs execution logs
```

## 2. Background Scheduler & Manual Trigger

- **Periodic Sync:** `GmailBackgroundMonitor` runs during FastAPI lifespan (`backend/app/main.py`) when `GMAIL_MONITORING_ENABLED=true` and Gmail OAuth client credentials are configured (`effective_gmail_poll_interval_seconds`: `10s` in `APP_MODE=demo`, `>=30s` in `production`), locked by `_AGENT_RUN_LOCK`.
- **Manual Check:** Citizens can trigger `POST /api/tracking/check-updates` (`Check for Updates` button on Dashboard, My Complaints, and Complaint Details). Scopes strictly to `current_user["id"]`.
- **Frontend Auto-Refresh:** Dashboard, My Complaints, and active Complaint Detail views auto-poll every `10 seconds` when active Demo complaints exist and refresh automatically when validated updates arrive.
- **Demo Simulation:** In Demo Mode (`APP_MODE=demo`), `POST /api/complaints/demo/simulate-reply/{id}` generates a clearly labeled `[SIMULATED DEMO REPLY]` MIME message for testing when live Gmail credentials aren't interactive. Disabled (`403`) in `production`.
