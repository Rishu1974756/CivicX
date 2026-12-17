# CivicX — MongoDB Atlas Database Architecture

**Database Name:** `one_click_report` (`backend/app/database/mongodb.py`, `backend/app/database/indexes.py`, `backend/app/database/migrations/manager.py`)

Raw photograph binaries and Base64 blobs are NEVER stored in MongoDB. Images are stored in Cloudinary and referenced solely via asset/public IDs and secure delivery metadata.

## 1. Collections Verified in `one_click_report` (27 Collections)

| Collection | Purpose | Key Indexes / Guarantees |
| :--- | :--- | :--- |
| `users` | Citizen identity, local bcrypt hash, linked Google subject `google_id`, `auth_providers`, mobile/profile flags | Partial unique `email` & `google_id`; original `_id` preserved during linking |
| `gmail_connections` | Per-user Gmail OAuth tokens (`encrypted_access_token`, `encrypted_refresh_token` encrypted at rest via Fernet), `gmail_email`, `granted_scopes`, `token_expiry`, `connection_status`, `last_sync_at`, `last_history_id` | Partial unique `user_id`; `(gmail_email)`, `(connection_status, last_sync_at)` |
| `login_history` | Audit log of local & Google sign-ins (`login_method`, `ip_address`, `user_agent`, timestamp) | `(user_id, login_time)` & `(user_id, login_at)` |
| `complaints` | Master citizen grievance record, GPS GeoJSON Point, authority/category, `app_mode`, `is_demo`, `status`, `internal_status`, `version`, `resolution_feedback` | Partial unique `internal_complaint_id` & `reference_number`; 2dsphere `location.geo`; `(image_phash, sector)`; `(user_id, status, created_at)` |
| `complaint_images` | Normalized Cloudinary metadata (`public_id`, `asset_id`, `secure_url`, `thumbnail_url`, `format`, `width`, `height`, `size_bytes`, `access_type`, `phash`, `sha256`, `kind`) | `(complaint_id, uploaded_at)`, `(user_id, image_phash)` |
| `analysis_drafts` | Pre-confirmation staged complaint drafts + `version` + `confirmation` state | Unique `analysis_id`, TTL / user scoping |
| `states` | All 28 Indian States and 8 Union Territories (36 seeded records) | `(name)` |
| `cities` | Major municipalities linked via `state_id` | `(state_id, name)` |
| `jurisdictions` | Jurisdiction classifications (`urban`, `rural`, `highway`) | `(state_id, jurisdiction_type)` |
| `sectors` | Canonical 9 civic grievance sectors | `(name)` |
| `categories` | Canonical 24 civic issue categories with keyword mappings | `(sector_id, active)`, `(keywords)` |
| `authorities` | Verified municipal, state, and central grievance authorities | `(active, verification_status)`, `(state_ids)`, `(supported_sectors)` |
| `authority_rules` | Deterministic routing weights (`state_id`, `sector_id`, `priority`) | `(state_id, sector_id, active, priority)` |
| `integrations` | Adapter metadata, supported capabilities, credential env refs, and authorization status | `(adapter_key)`, `(access_status, enabled)` |
| `submissions` | Individual submission attempts with idempotency tracking and error codes | Partial unique `idempotency_key`; `(complaint_id, created_at)` |
| `status_history` | Append-only lifecycle events separating CivicX actions, simulated demo replies, and verified official status updates | `(complaint_id, created_at)` |
| `email_messages` | Outbound demo dispatches & inbound tracked replies (`gmail_message_id`, `gmail_thread_id`, `rfc_message_id`, extracted analysis, `processing_status`) | Partial unique `gmail_message_id` (deduplication); `(complaint_id, received_at)`; `(gmail_thread_id)` |
| `email_threads` | Thread-to-complaint mapping for deterministic email correlation | Partial unique `thread_id`; `(complaint_id)` |
| `agent_runs` | Execution checkpoints, counts, and redacted errors for `GmailTrackingAgent` | `(agent_name, started_at)` |
| `notifications` | Deduplicated citizen alerts (`notification_id`, `dedup_key`, `read`) | Partial unique `(user_id, dedup_key)`; `(user_id, read, created_at)` |
| `follow_up_tasks` | Citizen-confirmed manual reminder records (never auto-spams authorities) | `(complaint_id, status)` |
| `resolution_feedback` | Independent citizen verification (`confirmed_resolved`, `still_unresolved`, `not_checked`, optional resolution photo) | `(complaint_id, created_at)` |
| `knowledge_documents` | Metadata and SHA-256 checksums for RAG-indexed official manuals | `(authority_id, integration_id)`, `(checksum)` |
| `duplicate_reports` | Logs privacy-preserving duplicate proximity alerts shown during reporting | `(complaint_id)` |
| `audit_logs` | Security and lifecycle audit trail across auth, draft edits, submissions, and verification | `(user_id, created_at)`, `(action, created_at)` |
| `system_config` | Persistent checkpoints (e.g., `gmail_sync_state` `history_id`) | `_id` key |
| `revoked_tokens` | JWT `jti` denylist populated on `POST /api/auth/logout` | Partial unique `jti`; TTL index `expires_at` (`expireAfterSeconds=0`) |
| `schema_migrations` | Idempotent versioned schema & seed execution ledger (`001`–`004`) | `_id` migration ID |

## 2. Concurrency, Resilience & Data Safety Controls

- **Optimistic Version Control:** `update_complaint_tracking` supports `expected_version` and atomically increments `version` (`$inc: {"version": 1}`).
- **Non-Destructive Partial Indexes:** All unique indexes use `partialFilterExpression` (`{"$type": "string"}`) and pre-check duplicate values via aggregation instead of deleting legacy documents.
- **Transient DNS & Socket Recovery:** `_get_client()` retries `mongodb+srv://` DNS resolution timeouts with public resolver prioritization (`8.8.8.8`, `1.1.1.1`) and configures `maxIdleTimeMS=30000`, `retryReads=True`, `retryWrites=True`, raising HTTP `503` without leaking credentials.
