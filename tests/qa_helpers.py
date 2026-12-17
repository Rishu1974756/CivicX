from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple
import uuid

from bson import ObjectId
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.exceptions import ConflictError, ExternalServiceError, NotFoundError  # noqa: E402
from app.main import create_app  # noqa: E402
from app.rag.retriever import AuthorityRagRetriever  # noqa: E402


class DeterministicEmbeddings(Embeddings):
    """Fast offline deterministic 64-d trigram embeddings for repeatable RAG testing."""

    dim = 64

    def _embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        cleaned = (text or "").lower()
        if len(cleaned) < 3:
            cleaned = cleaned.ljust(3)
        for i in range(len(cleaned) - 2):
            gram = cleaned[i : i + 3].encode("utf-8")
            idx = int(hashlib.md5(gram).hexdigest(), 16) % self.dim
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)


class InMemoryRepository:
    """In-memory repository test double supporting failure simulation for DB outage tests."""

    def __init__(self, fail_operations: bool = False) -> None:
        self.users: Dict[str, Dict[str, Any]] = {}
        self.login_history: List[Dict[str, Any]] = []
        self.drafts: Dict[str, Dict[str, Any]] = {}
        self.complaints: Dict[str, Dict[str, Any]] = {}
        self.submissions: List[Dict[str, Any]] = []
        self.status_history: List[Dict[str, Any]] = []
        self.audit_logs: List[Dict[str, Any]] = []
        self.knowledge_documents: Dict[str, Dict[str, Any]] = {}
        self.complaint_images: List[Dict[str, Any]] = []
        self.duplicate_reports: List[Dict[str, Any]] = []
        self.email_messages: List[Dict[str, Any]] = []
        self.email_threads: Dict[str, Dict[str, Any]] = {}
        self.agent_runs: List[Dict[str, Any]] = []
        self.notifications: List[Dict[str, Any]] = []
        self.follow_up_tasks: List[Dict[str, Any]] = []
        self.resolution_feedback: List[Dict[str, Any]] = []
        self.system_config: Dict[str, Dict[str, Any]] = {}
        self.revoked_tokens: Dict[str, Dict[str, Any]] = {}
        self.gmail_connections: Dict[str, Dict[str, Any]] = {}
        self.fail_operations = fail_operations

    def run_migrations(self, force_resync_reference: bool = False) -> Dict[str, Any]:
        return {"executed": [], "skipped": True}

    def _guard(self, operation: str) -> None:
        if self.fail_operations:
            raise ExternalServiceError(f"Simulated database failure during {operation}.")

    def ping(self) -> Tuple[bool, Optional[str]]:
        if self.fail_operations:
            return False, "MongoDB unavailable (SimulatedFailure)"
        return True, None

    def health_check(self, include_rw_test: bool = False) -> Dict[str, Any]:
        if self.fail_operations:
            return {
                "connected": False,
                "server_reachable": False,
                "auth_succeeded": False,
                "database_accessible": False,
                "collections_accessible": False,
                "indexes_ready": False,
                "database_name": "in_memory",
                "collections": [],
                "read_write_verified": False if include_rw_test else None,
                "error": "MongoDB unavailable (SimulatedFailure)",
            }
        return {
            "connected": True,
            "server_reachable": True,
            "auth_succeeded": True,
            "database_accessible": True,
            "collections_accessible": True,
            "indexes_ready": True,
            "database_name": "in_memory",
            "collections": ["users", "complaints", "login_history", "analysis_drafts"],
            "read_write_verified": True if include_rw_test else None,
            "error": None,
        }

    def ensure_indexes(self) -> None:
        self._guard("ensure_indexes")

    def create_user(
        self,
        email: str,
        password_hash: str,
        full_name: str,
        mobile_number: str,
        auth_provider: str = "local",
        email_verified: bool = False,
    ) -> Dict[str, Any]:
        self._guard("create_user")
        norm_email = email.lower().strip()
        if any(u["email"] == norm_email for u in self.users.values()):
            raise ConflictError("An account with this email already exists.")
        uid = str(ObjectId())
        now = datetime.now(timezone.utc)
        cleaned_mobile = mobile_number.strip()
        user = {
            "id": uid,
            "email": norm_email,
            "password_hash": password_hash,
            "full_name": full_name.strip(),
            "mobile": cleaned_mobile,
            "mobile_number": cleaned_mobile,
            "mobile_verified": False,
            "google_id": None,
            "profile_picture": None,
            "auth_provider": auth_provider,
            "auth_providers": [auth_provider],
            "email_verified": bool(email_verified),
            "profile_completed": bool(full_name.strip() and cleaned_mobile),
            "is_active": True,
            "last_login_at": now,
            "created_at": now,
            "updated_at": now,
        }
        self.users[uid] = user
        return dict(user)

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        self._guard("get_user_by_email")
        norm = email.lower().strip()
        for user in self.users.values():
            if user["email"] == norm:
                return dict(user)
        return None

    def get_user_by_google_id(self, google_id: str) -> Optional[Dict[str, Any]]:
        self._guard("get_user_by_google_id")
        cleaned = str(google_id or "").strip()
        if not cleaned:
            return None
        for user in self.users.values():
            if user.get("google_id") == cleaned:
                return dict(user)
        return None

    def create_google_user(
        self,
        google_id: str,
        email: str,
        full_name: str,
        profile_picture: Optional[str] = None,
        email_verified: bool = True,
    ) -> Dict[str, Any]:
        self._guard("create_google_user")
        cleaned_gid = str(google_id or "").strip()
        norm_email = email.lower().strip()
        if any(u.get("google_id") == cleaned_gid for u in self.users.values()):
            raise ConflictError("An account with this Google profile already exists.")
        if any(u["email"] == norm_email for u in self.users.values()):
            raise ConflictError("An account with this email already exists.")
        uid = str(ObjectId())
        now = datetime.now(timezone.utc)
        user = {
            "id": uid,
            "google_id": cleaned_gid,
            "full_name": full_name.strip() or norm_email.split("@")[0],
            "email": norm_email,
            "mobile": None,
            "mobile_number": "",
            "profile_picture": profile_picture,
            "auth_provider": "google",
            "auth_providers": ["google"],
            "email_verified": bool(email_verified),
            "created_at": now,
            "updated_at": now,
        }
        self.users[uid] = user
        return dict(user)

    def link_google_account(
        self,
        *,
        user_id: str,
        google_id: str,
        profile_picture: Optional[str] = None,
        email_verified: bool = True,
    ) -> Dict[str, Any]:
        self._guard("link_google_account")
        cleaned_gid = str(google_id or "").strip()
        if not cleaned_gid:
            raise ConflictError("Invalid Google subject identifier.")
        for other_id, other_user in self.users.items():
            if other_id != str(user_id) and other_user.get("google_id") == cleaned_gid:
                raise ConflictError("This Google account is already linked to another CivicX account.")
        user = self.users.get(str(user_id))
        if not user:
            raise NotFoundError("User account not found.")
        current_gid = user.get("google_id")
        if current_gid and current_gid != cleaned_gid:
            raise ConflictError("This CivicX account is already linked to a different Google account.")
        providers = list(user.get("auth_providers") or [])
        if user.get("password_hash") and "local" not in providers:
            providers.append("local")
        if "google" not in providers:
            providers.append("google")
        now = datetime.now(timezone.utc)
        user["google_id"] = cleaned_gid
        user["auth_providers"] = providers
        user["email_verified"] = bool(user.get("email_verified") or email_verified)
        if not user.get("profile_picture") and profile_picture:
            user["profile_picture"] = profile_picture
        user["updated_at"] = now
        user["last_login_at"] = now
        return dict(user)

    def touch_google_provider_metadata(
        self,
        *,
        user_id: str,
        profile_picture: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        user = self.users.get(str(user_id))
        if not user:
            return None
        providers = list(user.get("auth_providers") or [])
        if user.get("password_hash") and "local" not in providers:
            providers.append("local")
        if "google" not in providers:
            providers.append("google")
        user["auth_providers"] = providers
        if not user.get("profile_picture") and profile_picture:
            user["profile_picture"] = profile_picture
        user["email_verified"] = True
        return dict(user)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        self._guard("get_user_by_id")
        user = self.users.get(str(user_id))
        return dict(user) if user else None

    def update_user_profile(self, user_id: str, full_name: str, mobile_number: str) -> Dict[str, Any]:
        self._guard("update_user_profile")
        user = self.users.get(str(user_id))
        if not user:
            raise NotFoundError("User account not found.")
        user["full_name"] = full_name.strip()
        cleaned_mobile = mobile_number.strip()
        user["mobile"] = cleaned_mobile
        user["mobile_number"] = cleaned_mobile
        user["profile_completed"] = bool(user["full_name"] and cleaned_mobile)
        user["updated_at"] = datetime.now(timezone.utc)
        return dict(user)

    def record_login(
        self,
        user_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        login_method: str = "local",
        status: str = "success",
    ) -> None:
        if self.fail_operations:
            return
        now = datetime.now(timezone.utc)
        self.login_history.append(
            {
                "id": str(ObjectId()),
                "user_id": str(user_id),
                "login_method": login_method,
                "status": status,
                "login_at": now,
                "login_time": now,
                "ip_address": ip_address,
                "user_agent": (user_agent or "")[:200],
            }
        )
        if status == "success" and str(user_id) in self.users:
            self.users[str(user_id)]["last_login_at"] = now

    def get_login_history(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        self._guard("get_login_history")
        matching = [h for h in self.login_history if h["user_id"] == str(user_id)]
        return list(reversed(matching))[:limit]

    def save_analysis_draft(self, draft: Dict[str, Any]) -> Dict[str, Any]:
        self._guard("save_analysis_draft")
        copy = dict(draft)
        self.drafts[copy["analysis_id"]] = copy
        return dict(copy)

    def get_analysis_draft(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        self._guard("get_analysis_draft")
        draft = self.drafts.get(analysis_id)
        if draft and draft["user_id"] == str(user_id):
            return dict(draft)
        return None

    def update_analysis_draft(self, analysis_id: str, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        self._guard("update_analysis_draft")
        draft = self.drafts.get(analysis_id)
        if not draft or draft["user_id"] != str(user_id):
            return None
        draft.update(updates)
        return dict(draft)

    def delete_analysis_draft(self, analysis_id: str, user_id: str) -> bool:
        self._guard("delete_analysis_draft")
        draft = self.drafts.get(analysis_id)
        if not draft or draft["user_id"] != str(user_id):
            return False
        self.drafts.pop(analysis_id, None)
        return True

    def find_duplicate_complaint(
        self,
        user_id: str,
        image_hash: str,
        authority_id: str,
        idempotency_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        self._guard("find_duplicate_complaint")
        for c in self.complaints.values():
            if c["user_id"] != str(user_id):
                continue
            if idempotency_key and c.get("idempotency_key") == idempotency_key and c["status"] != "Submission Failed":
                return dict(c)
            if (
                c["image_hash"] == image_hash
                and c["authority_id"] == authority_id
                and c["status"] != "Submission Failed"
            ):
                return dict(c)
        return None

    def insert_complaint(self, complaint_data: Dict[str, Any]) -> Dict[str, Any]:
        self._guard("insert_complaint")
        cid = complaint_data["internal_complaint_id"]
        if cid in self.complaints:
            raise ConflictError("Duplicate complaint ID.")
        stored = dict(complaint_data)
        stored["id"] = str(ObjectId())
        stored.setdefault("reference_number", cid)
        self.complaints[cid] = stored
        return dict(stored)

    def get_complaints_by_user(
        self,
        user_id: str,
        limit: Optional[int] = None,
        skip: int = 0,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        self._guard("get_complaints_by_user")
        rows = [
            dict(c)
            for c in self.complaints.values()
            if c["user_id"] == str(user_id)
            and (not status_filter or status_filter == "ALL" or c.get("status") == status_filter)
        ]
        rows.sort(key=lambda item: item["created_at"], reverse=True)
        if skip > 0:
            rows = rows[skip:]
        if limit is not None and limit > 0:
            rows = rows[:limit]
        return rows

    def get_complaint_by_internal_id(self, internal_complaint_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        self._guard("get_complaint_by_internal_id")
        c = self.complaints.get(internal_complaint_id)
        if c and c["user_id"] == str(user_id):
            return dict(c)
        return None

    def update_complaint_tracking(
        self,
        internal_complaint_id: str,
        user_id: str,
        updates: Dict[str, Any],
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        self._guard("update_complaint_tracking")
        c = self.complaints.get(internal_complaint_id)
        if not c or c["user_id"] != str(user_id):
            raise NotFoundError("Complaint not found.")
        current_ver = int(c.get("version") or 1)
        if expected_version is not None and current_ver != expected_version:
            raise ConflictError("Complaint record was updated concurrently.")
        c.update(updates)
        c["version"] = current_ver + 1
        c["updated_at"] = datetime.now(timezone.utc)
        return dict(c)

    def count_complaints_by_user(self, user_id: str, status_filter: Optional[str] = None) -> int:
        self._guard("count_complaints_by_user")
        return len(self.get_complaints_by_user(user_id=user_id, status_filter=status_filter))

    def find_complaint_by_reference(self, reference_number: str) -> Optional[Dict[str, Any]]:
        cleaned = str(reference_number or "").strip()
        for c in self.complaints.values():
            if c.get("reference_number") == cleaned or c.get("internal_complaint_id") == cleaned:
                return dict(c)
        return None

    def find_complaint_by_government_id(self, government_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(government_id or "").strip()
        for c in self.complaints.values():
            if c.get("government_id") == cleaned or c.get("citizen_provided_official_id") == cleaned:
                return dict(c)
        return None

    def find_nearby_similar_complaints(
        self,
        *,
        latitude: float,
        longitude: float,
        sector: str,
        image_phash: Optional[str] = None,
        radius_meters: float = 250.0,
        days: int = 14,
        exclude_complaint_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        matches: List[Tuple[float, Dict[str, Any]]] = []
        phash_match = False
        for c in self.complaints.values():
            if c.get("status") == "Submission Failed":
                continue
            if exclude_complaint_id and c.get("internal_complaint_id") == exclude_complaint_id:
                continue
            if c.get("sector") != sector:
                continue
            created = c.get("created_at")
            if isinstance(created, datetime) and created < cutoff:
                continue
            d_lat = math.radians(float(c.get("latitude", 0.0)) - float(latitude))
            d_lon = math.radians(float(c.get("longitude", 0.0)) - float(longitude))
            a = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(float(latitude))) * math.cos(math.radians(float(c.get("latitude", 0.0)))) * math.sin(d_lon / 2) ** 2
            dist = 6371000.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))
            same_phash = bool(image_phash and c.get("image_phash") == image_phash)
            if same_phash:
                phash_match = True
            if dist <= radius_meters or same_phash:
                matches.append((dist, c))
        min_d = round(min((d for d, _ in matches)), 1) if matches else None
        latest = max((c.get("created_at") for _, c in matches if c.get("created_at")), default=None)
        return {
            "has_similar": len(matches) > 0,
            "similar_count": len(matches),
            "min_distance_meters": min_d,
            "same_image_match": phash_match,
            "latest_reported_at": latest.isoformat() if hasattr(latest, "isoformat") else None,
            "sample_status": matches[0][1].get("status") if matches else None,
        }

    def next_submission_attempt_number(self, complaint_id: str, user_id: str) -> int:
        if self.fail_operations:
            return 1
        return len([s for s in self.submissions if s["complaint_id"] == str(complaint_id) and s["user_id"] == str(user_id)]) + 1

    def record_submission_attempt(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        self._guard("record_submission_attempt")
        key = entry.get("idempotency_key")
        if key and any(s.get("idempotency_key") == key for s in self.submissions):
            raise ConflictError("Duplicate submission idempotency key.")
        row = dict(entry)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.submissions.append(row)
        return dict(row)

    def list_submissions_for_complaint(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        self._guard("list_submissions_for_complaint")
        rows = [dict(s) for s in self.submissions if s["complaint_id"] == str(complaint_id) and s["user_id"] == str(user_id)]
        return list(reversed(rows))

    def append_status_history(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        if self.fail_operations:
            return dict(entry)
        row = dict(entry)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.status_history.append(row)
        return dict(row)

    def get_status_history(self, complaint_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._guard("get_status_history")
        return [
            dict(h)
            for h in self.status_history
            if h["complaint_id"] == str(complaint_id)
            and (user_id is None or h.get("user_id") in (None, str(user_id)))
        ]

    def record_audit_log(self, entry: Dict[str, Any]) -> None:
        if self.fail_operations:
            return
        row = dict(entry)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.audit_logs.append(row)

    def list_states(self) -> List[Dict[str, Any]]:
        self._guard("list_states")
        from app.database.seeds.india_geo import INDIA_STATES_AND_UTS
        return [{"id": s["_id"], **s} for s in INDIA_STATES_AND_UTS]

    def list_cities(self, state_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._guard("list_cities")
        from app.database.seeds.india_geo import INDIA_MAJOR_CITIES
        return [
            {"id": c["_id"], **c}
            for c in INDIA_MAJOR_CITIES
            if state_id is None or c["state_id"] == state_id
        ]

    def list_integrations_catalog(self) -> List[Dict[str, Any]]:
        self._guard("list_integrations_catalog")
        return []

    def list_authorities_catalog(self) -> List[Dict[str, Any]]:
        self._guard("list_authorities_catalog")
        return []

    def upsert_knowledge_document(self, doc_meta: Dict[str, Any]) -> None:
        if self.fail_operations:
            return
        did = doc_meta.get("_id") or f"{doc_meta.get('authority_id')}_{doc_meta.get('title')}"
        self.knowledge_documents[did] = dict(doc_meta)

    def list_knowledge_documents(self, authority_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._guard("list_knowledge_documents")
        return [
            dict(v)
            for v in self.knowledge_documents.values()
            if authority_id is None or v.get("authority_id") == authority_id
        ]

    def record_complaint_image(self, image_doc: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(image_doc)
        row["id"] = str(ObjectId())
        row.setdefault("uploaded_at", datetime.now(timezone.utc))
        self.complaint_images.append(row)
        return dict(row)

    def record_duplicate_report(self, entry: Dict[str, Any]) -> None:
        row = dict(entry)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.duplicate_reports.append(row)

    def has_email_message(self, gmail_message_id: str) -> bool:
        return any(m.get("gmail_message_id") == str(gmail_message_id) for m in self.email_messages)

    def find_email_by_rfc_message_id(self, rfc_message_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(rfc_message_id or "").strip()
        if not cleaned:
            return None
        for m in self.email_messages:
            if m.get("rfc_message_id") == cleaned:
                return dict(m)
        return None

    def record_email_message(self, msg_doc: Dict[str, Any]) -> Dict[str, Any]:
        gid = msg_doc.get("gmail_message_id")
        if gid and self.has_email_message(str(gid)):
            raise ConflictError("Email message already processed.")
        row = dict(msg_doc)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.email_messages.append(row)
        return dict(row)

    def list_email_messages_for_complaint(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        return [
            dict(m)
            for m in reversed(self.email_messages)
            if m.get("complaint_id") == str(complaint_id) and m.get("user_id") == str(user_id)
        ]

    def list_pending_review_emails(self, user_id: str) -> List[Dict[str, Any]]:
        return [
            dict(m)
            for m in reversed(self.email_messages)
            if m.get("user_id") == str(user_id) and m.get("processing_status") == "queued_for_review"
        ]

    def upsert_email_thread(self, thread_doc: Dict[str, Any]) -> None:
        tid = str(thread_doc.get("thread_id") or "").strip()
        if tid:
            self.email_threads[tid] = dict(thread_doc)

    def get_email_thread(self, thread_id: str) -> Optional[Dict[str, Any]]:
        t = self.email_threads.get(str(thread_id or "").strip())
        return dict(t) if t else None

    def record_agent_run(self, run_doc: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(run_doc)
        row["id"] = str(ObjectId())
        row.setdefault("started_at", datetime.now(timezone.utc))
        self.agent_runs.append(row)
        return dict(row)

    def update_agent_run(self, run_id: str, patch: Dict[str, Any]) -> None:
        for r in self.agent_runs:
            if r.get("id") == str(run_id) or r.get("run_id") == str(run_id):
                r.update(patch)

    def list_agent_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        return [dict(r) for r in reversed(self.agent_runs)][:limit]

    def create_notification(self, notif_doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        dk = notif_doc.get("dedup_key")
        uid = str(notif_doc.get("user_id") or "")
        if dk and any(n.get("user_id") == uid and n.get("dedup_key") == dk for n in self.notifications):
            return None
        row = dict(notif_doc)
        row["id"] = str(ObjectId())
        row.setdefault("read", False)
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.notifications.append(row)
        return dict(row)

    def list_notifications(self, user_id: str, limit: int = 30, unread_only: bool = False) -> List[Dict[str, Any]]:
        rows = [
            dict(n)
            for n in reversed(self.notifications)
            if n.get("user_id") == str(user_id) and (not unread_only or not n.get("read"))
        ]
        return rows[:limit]

    def mark_notification_read(self, notification_id: str, user_id: str) -> bool:
        for n in self.notifications:
            if (n.get("id") == str(notification_id) or n.get("notification_id") == str(notification_id)) and n.get("user_id") == str(user_id):
                n["read"] = True
                n["read_at"] = datetime.now(timezone.utc)
                return True
        return False

    def mark_all_notifications_read(self, user_id: str) -> int:
        count = 0
        for n in self.notifications:
            if n.get("user_id") == str(user_id) and not n.get("read"):
                n["read"] = True
                n["read_at"] = datetime.now(timezone.utc)
                count += 1
        return count

    def create_follow_up_task(self, task_doc: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(task_doc)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.follow_up_tasks.append(row)
        return dict(row)

    def list_follow_up_tasks(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        return [
            dict(t)
            for t in reversed(self.follow_up_tasks)
            if t.get("complaint_id") == str(complaint_id) and t.get("user_id") == str(user_id)
        ]

    def save_resolution_feedback(self, feedback_doc: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(feedback_doc)
        row["id"] = str(ObjectId())
        row.setdefault("created_at", datetime.now(timezone.utc))
        self.resolution_feedback.append(row)
        return dict(row)

    def list_resolution_feedback(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        return [
            dict(f)
            for f in reversed(self.resolution_feedback)
            if f.get("complaint_id") == str(complaint_id) and f.get("user_id") == str(user_id)
        ]

    def get_system_config(self, key: str) -> Optional[Dict[str, Any]]:
        val = self.system_config.get(key)
        return dict(val) if val else None

    def set_system_config(self, key: str, value: Dict[str, Any]) -> None:
        self.system_config[key] = dict(value)

    def revoke_token(self, jti: str, user_id: str, expires_at: datetime) -> None:
        if jti:
            self.revoked_tokens[jti] = {"jti": jti, "user_id": str(user_id), "expires_at": expires_at}

    def is_token_revoked(self, jti: Optional[str]) -> bool:
        return bool(jti and str(jti) in self.revoked_tokens)

    def upsert_gmail_connection(self, connection_doc: Dict[str, Any]) -> Dict[str, Any]:
        uid = str(connection_doc["user_id"])
        now = datetime.now(timezone.utc)
        existing = self.gmail_connections.get(uid, {})
        merged = dict(existing)
        for k, v in connection_doc.items():
            if v is not None:
                merged[k] = v
        merged["user_id"] = uid
        if merged.get("gmail_email"):
            merged["gmail_email"] = str(merged["gmail_email"]).strip().lower()
        merged.setdefault("connection_status", "connected")
        merged.setdefault("connected_at", now)
        merged["updated_at"] = now
        self.gmail_connections[uid] = merged
        return dict(merged)

    def get_gmail_connection(self, user_id: str) -> Optional[Dict[str, Any]]:
        conn = self.gmail_connections.get(str(user_id))
        return dict(conn) if conn else None

    def get_gmail_connection_by_email(self, gmail_email: str) -> Optional[Dict[str, Any]]:
        cleaned = str(gmail_email or "").strip().lower()
        for conn in self.gmail_connections.values():
            if conn.get("gmail_email") == cleaned:
                return dict(conn)
        return None

    def update_gmail_connection_tokens(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        uid = str(user_id)
        if uid not in self.gmail_connections:
            return None
        self.gmail_connections[uid].update(updates)
        self.gmail_connections[uid]["updated_at"] = datetime.now(timezone.utc)
        return dict(self.gmail_connections[uid])

    def delete_gmail_connection(self, user_id: str) -> bool:
        return self.gmail_connections.pop(str(user_id), None) is not None

    def list_active_gmail_connections(self) -> List[Dict[str, Any]]:
        return [
            dict(c)
            for c in self.gmail_connections.values()
            if c.get("connection_status") in {"connected", "active"}
        ]

    def list_active_email_tracked_complaints(
        self,
        user_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        terminal = {"closed", "citizen_confirmed_resolution", "rejected"}
        out = []
        for c in self.complaints.values():
            if user_id and c.get("user_id") != str(user_id):
                continue
            if c.get("internal_status") in terminal:
                continue
            if c.get("submission_method") == "official_email" or c.get("gmail_thread_id") or c.get("is_demo"):
                out.append(dict(c))
        return out[:limit]

    def delete_user_account_and_data(self, user_id: str) -> Dict[str, int]:
        uid = str(user_id)
        u_del = 1 if self.users.pop(uid, None) else 0
        g_del = 1 if self.gmail_connections.pop(uid, None) else 0
        c_keys = [k for k, v in self.complaints.items() if v.get("user_id") == uid]
        for k in c_keys:
            self.complaints.pop(k, None)
        d_keys = [k for k, v in self.drafts.items() if v.get("user_id") == uid]
        for k in d_keys:
            self.drafts.pop(k, None)
        t_keys = [k for k, v in self.email_threads.items() if v.get("user_id") == uid]
        for k in t_keys:
            self.email_threads.pop(k, None)
        orig_msgs = len(self.email_messages)
        self.email_messages = [m for m in self.email_messages if m.get("user_id") != uid and m.get("complaint_id") not in c_keys]
        self.notifications = [n for n in self.notifications if n.get("user_id") != uid]
        self.login_history = [h for h in self.login_history if h.get("user_id") != uid]
        return {
            "users_deleted": u_del,
            "gmail_connections_deleted": g_del,
            "complaints_deleted": len(c_keys),
            "email_messages_deleted": orig_msgs - len(self.email_messages),
            "email_threads_deleted": len(t_keys),
        }


def make_image_bytes(
    fmt: str = "JPEG",
    size: Tuple[int, int] = (80, 80),
    color: Tuple[int, int, int] = (45, 110, 75),
) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def create_qa_client(settings: Settings, repo: InMemoryRepository, rag: AuthorityRagRetriever) -> TestClient:
    app = create_app(
        settings_override=settings,
        repo_override=repo,
        rag_retriever_override=rag,
    )
    return TestClient(app)


def register_user_and_headers(
    client: TestClient,
    email: str = "citizen1@example.com",
    mobile: str = "9876543210",
    full_name: str = "Citizen One",
    password: str = "CitizenPass@2026",
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "mobile_number": mobile,
            "email": email,
            "password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]
