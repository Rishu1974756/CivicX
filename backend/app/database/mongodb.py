from datetime import datetime, timedelta, timezone
import logging
import math
import threading
import time
from typing import Any, Dict, List, NoReturn, Optional, Tuple
import uuid

from bson import ObjectId
import certifi
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import (
    AutoReconnect,
    ConfigurationError as PyMongoConfigError,
    ConnectionFailure,
    DuplicateKeyError,
    NetworkTimeout,
    OperationFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

from app.core.config import Settings
from app.core.exceptions import (
    ConflictError,
    ConfigurationError,
    ExternalServiceError,
    NotFoundError,
    redact_secrets,
)
from app.database.indexes import CORE_COLLECTION_NAMES, ensure_all_indexes
from app.database.migrations import run_all_migrations


logger = logging.getLogger(__name__)

_LEGACY_STATUS_MAP = {
    "Open": "Prepared",
    "In Progress": "Submitted",
    "Resolved": "Government Resolved",
    "Rejected": "Government Rejected",
}


def _serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if doc is None:
        return None
    copy = dict(doc)
    if "_id" in copy:
        copy["id"] = str(copy.pop("_id"))
    return copy


def _normalize_complaint_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Normalize both modern FastAPI complaints and legacy Streamlit complaint records
    without mutating or damaging existing database records.
    """
    serialized = _serialize_doc(doc)
    if serialized is None:
        return None

    fallback_id = serialized.get("internal_complaint_id") or serialized.get("id") or ""
    raw_status = str(serialized.get("status") or "Prepared")
    gov_id = serialized.get("government_id")

    if raw_status == "Open":
        normalized_status = "Submitted" if gov_id else "Prepared"
    else:
        normalized_status = _LEGACY_STATUS_MAP.get(raw_status, raw_status)

    serialized.setdefault("internal_complaint_id", fallback_id)
    serialized.setdefault("reference_number", fallback_id)
    serialized.setdefault("authority_id", "swachhata_mohua")
    serialized.setdefault("authority_name", "Swachhata (MoHUA)")
    serialized.setdefault("sector", "sanitation")
    serialized.setdefault("submission_method", "official_api")
    serialized.setdefault(
        "submission_result",
        {
            "success": bool(gov_id),
            "message": "Submitted" if gov_id else "Legacy complaint record",
        },
    )
    serialized.setdefault("visual_evidence", [])
    serialized.setdefault("rag_sources", [])
    serialized.setdefault("image_hash", "")
    serialized.setdefault(
        "image_evidence_status",
        "SAVED" if serialized.get("image_url") else "LEGACY_NO_IMAGE",
    )
    serialized["category_id"] = str(serialized.get("category_id", ""))
    serialized["status"] = normalized_status
    if not serialized.get("internal_status"):
        serialized["internal_status"] = (
            "registered"
            if normalized_status in {"Submitted", "Government Assigned", "Government Resolved", "Government Rejected", "Government Status Unavailable"}
            else "portal_handoff"
            if normalized_status == "Awaiting Citizen Action"
            else "failed"
            if normalized_status == "Submission Failed"
            else "prepared"
        )
    if "official_status" not in serialized:
        serialized["official_status"] = (
            "assigned"
            if normalized_status == "Government Assigned"
            else "resolved"
            if normalized_status == "Government Resolved"
            else "rejected"
            if normalized_status == "Government Rejected"
            else None
        )
    serialized.setdefault("submissions_count", 0)
    serialized.setdefault("app_mode", "demo")
    serialized.setdefault("is_simulated", False)
    serialized.setdefault("lifecycle_stage", serialized.get("internal_status") or "prepared")
    serialized.setdefault("work_completion_percentage", None)
    serialized.setdefault("expected_completion_date", None)
    serialized.setdefault("version", 1)
    if not serialized.get("formal_description") and serialized.get("description"):
        serialized["formal_description"] = serialized["description"]
    serialized.setdefault("updated_at", serialized.get("created_at"))
    return serialized


def _raise_db_error(operation: str, exc: PyMongoError) -> NoReturn:
    """
    Log rich, secret-redacted MongoDB diagnostics server-side and raise a clear,
    accurate application error instead of hiding root causes behind generic messages.
    """
    code = getattr(exc, "code", None)
    code_name = getattr(exc, "codeName", None)
    safe_msg = redact_secrets(str(exc))
    logger.error(
        "MongoDB failure during %s: type=%s code=%s codeName=%s details=%s",
        operation,
        type(exc).__name__,
        code,
        code_name,
        safe_msg[:500],
    )

    if isinstance(exc, (ServerSelectionTimeoutError, NetworkTimeout, ConnectionFailure)):
        raise ExternalServiceError(
            "Unable to reach MongoDB server. Check network connectivity, TLS certificates, and Atlas IP access list.",
            status_code=503,
        ) from exc

    if isinstance(exc, OperationFailure):
        lower = safe_msg.lower()
        if code in {18, 8000} or "auth" in lower or "bad auth" in lower:
            raise ExternalServiceError(
                "MongoDB authentication failed. Verify the database username and password in .env.",
                status_code=503,
            ) from exc
        if code in {13} or "unauthorized" in lower or "not authorized" in lower:
            raise ExternalServiceError(
                "MongoDB user lacks permission for this database operation.",
                status_code=503,
            ) from exc
        raise ExternalServiceError(
            f"MongoDB command failed during {operation} (code={code}).",
            status_code=502,
        ) from exc

    if isinstance(exc, DuplicateKeyError):
        raise ConflictError("Duplicate record or index conflict in database.") from exc

    raise ExternalServiceError(f"Database operation '{operation}' failed ({type(exc).__name__}).") from exc


class MongoRepository:
    """MongoDB persistence layer preserving full evidence, authority, and tracking metadata."""

    def __init__(self, settings: Settings, client: Optional[MongoClient] = None) -> None:
        self._settings = settings
        self._client = client
        self._indexes_ready = False
        self._migrations_ready = False
        self._init_lock = threading.Lock()
        self._health_cache_lock = threading.Lock()
        self._health_cache_ts: float = 0.0
        self._health_cache_report: Optional[Dict[str, Any]] = None

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def _is_mock_client(self) -> bool:
        return self._client is not None and type(self._client).__name__ in {"MagicMock", "NonCallableMagicMock"}

    def _get_client(self) -> MongoClient:
        if self._client is None:
            uri = self._settings.MONGODB_URI.strip().strip('"').strip("'")
            if not uri:
                raise ConfigurationError("MONGODB_URI is not configured in .env.")
            kwargs: Dict[str, Any] = {
                "serverSelectionTimeoutMS": 20000,
                "connectTimeoutMS": 15000,
                "socketTimeoutMS": 30000,
                "maxIdleTimeMS": 30000,
                "heartbeatFrequencyMS": 10000,
                "maxPoolSize": 10,
                "minPoolSize": 0,
                "retryReads": True,
                "retryWrites": True,
            }
            lower_uri = uri.lower()
            if uri.startswith("mongodb+srv://") or "tls=true" in lower_uri or "ssl=true" in lower_uri:
                kwargs["tlsCAFile"] = certifi.where()

            last_cfg_exc: Optional[Exception] = None
            for attempt in range(1, 4):
                try:
                    self._client = MongoClient(uri, **kwargs)
                    return self._client
                except (PyMongoConfigError, ValueError) as exc:
                    last_cfg_exc = exc
                    safe_err = redact_secrets(str(exc))
                    lower_err = safe_err.lower()
                    is_dns_transient = any(
                        tok in lower_err
                        for tok in ("resolution lifetime expired", "dns", "timed out", "timeout", "nameserver")
                    )
                    if is_dns_transient and attempt < 3:
                        logger.warning("MongoDB SRV DNS lookup transient timeout (attempt %d/3); retrying with resilient DNS...", attempt)
                        try:
                            import dns.resolver  # type: ignore[import-untyped]

                            res = dns.resolver.get_default_resolver()
                            res.lifetime = 6.0
                            preferred = ["8.8.8.8", "1.1.1.1"]
                            res.nameservers = preferred + [n for n in res.nameservers if n not in preferred]
                        except Exception:
                            pass
                        time.sleep(0.4)
                        continue
                    logger.error("MongoDB client initialization failed: %s", safe_err)
                    if is_dns_transient:
                        raise ExternalServiceError(
                            "Unable to reach MongoDB server (DNS resolution timed out). Check network/DNS connectivity.",
                            status_code=503,
                        ) from exc
                    raise ConfigurationError("Invalid MONGODB_URI format in .env.") from exc
            if last_cfg_exc is not None:
                raise ConfigurationError("Invalid MONGODB_URI format in .env.") from last_cfg_exc
        return self._client

    @property
    def db(self):
        db_name = self._settings.MONGODB_DB_NAME.strip() or "one_click_report"
        return self._get_client()[db_name]

    def ensure_indexes(self) -> None:
        """
        Create required indexes safely across all CivicX collections using
        partialFilterExpression so legacy documents missing modern fields do not conflict.
        """
        if self._indexes_ready:
            return
        with self._init_lock:
            if self._indexes_ready:
                return
            if self._is_mock_client():
                self._indexes_ready = True
                return
            try:
                ensure_all_indexes(self.db)
                self._indexes_ready = True
            except PyMongoError as exc:
                _raise_db_error("ensure_indexes", exc)

    def run_migrations(self, force_resync_reference: bool = False) -> Dict[str, Any]:
        """Run backward-compatible, idempotent MongoDB migrations cleanly."""
        if self._migrations_ready and not force_resync_reference:
            return {"executed": [], "skipped": True}
        if not self._settings.MONGODB_URI.strip() or self._is_mock_client():
            return {"executed": [], "skipped": True}
        with self._init_lock:
            if self._migrations_ready and not force_resync_reference:
                return {"executed": [], "skipped": True}
            try:
                if not self._indexes_ready:
                    ensure_all_indexes(self.db)
                    self._indexes_ready = True
                result = run_all_migrations(self.db, self._settings, force_resync_reference=force_resync_reference)
                self._migrations_ready = True
                return result
            except PyMongoError as exc:
                _raise_db_error("run_migrations", exc)

    def fast_health_check(self, cache_ttl_seconds: float = 15.0) -> Dict[str, Any]:
        """
        Lightweight cached MongoDB ping suitable for frequent PaaS /health probes.
        Avoids scanning all collections and indexes on every health check.
        """
        now_mono = time.monotonic()
        with self._health_cache_lock:
            if self._health_cache_report is not None and (now_mono - self._health_cache_ts) < cache_ttl_seconds:
                return dict(self._health_cache_report)

        ok, err = self.ping()
        db_name = self._settings.MONGODB_DB_NAME.strip() or "one_click_report"
        report: Dict[str, Any] = {
            "connected": ok,
            "server_reachable": ok,
            "auth_succeeded": ok,
            "database_accessible": ok,
            "collections_accessible": ok,
            "indexes_ready": self._indexes_ready,
            "migrations_ready": self._migrations_ready,
            "database_name": db_name,
            "read_write_verified": None,
            "error": err,
        }
        with self._health_cache_lock:
            self._health_cache_ts = time.monotonic()
            self._health_cache_report = dict(report)
        return report

    def ping(self) -> Tuple[bool, Optional[str]]:
        """Check MongoDB health without leaking URI credentials."""
        try:
            self._get_client().admin.command("ping")
            return True, None
        except (ConfigurationError, ExternalServiceError) as exc:
            return False, exc.message
        except PyMongoError as exc:
            code = getattr(exc, "code", None)
            safe_msg = redact_secrets(str(exc))
            logger.error("MongoDB ping failed: type=%s code=%s details=%s", type(exc).__name__, code, safe_msg[:300])
            if isinstance(exc, OperationFailure) and (code in {18, 8000} or "auth" in safe_msg.lower()):
                return False, "MongoDB authentication failed"
            if isinstance(exc, (ServerSelectionTimeoutError, NetworkTimeout, ConnectionFailure)):
                return False, "MongoDB server unreachable / connection timeout"
            return False, f"MongoDB unavailable ({type(exc).__name__})"

    def health_check(self, include_rw_test: bool = False) -> Dict[str, Any]:
        """
        Comprehensive MongoDB health verification:
        - Server reachable & ping succeeds
        - Authentication succeeds
        - Database & required collections accessible
        - Indexes ensured cleanly
        - Optional temporary write/read/delete probe
        """
        report: Dict[str, Any] = {
            "connected": False,
            "server_reachable": False,
            "auth_succeeded": False,
            "database_accessible": False,
            "collections_accessible": False,
            "indexes_ready": False,
            "database_name": self._settings.MONGODB_DB_NAME,
            "collections": [],
            "read_write_verified": None,
            "error": None,
        }
        try:
            client = self._get_client()
            ping_res = client.admin.command("ping")
            if ping_res.get("ok") != 1:
                report["error"] = "MongoDB ping returned non-ok response"
                return report
            report["server_reachable"] = True
            report["auth_succeeded"] = True

            db = self.db
            existing_cols = sorted(db.list_collection_names())
            report["database_accessible"] = True
            report["collections"] = existing_cols

            # Verify collection handle access & index initialization across all 14+ collections
            for col_name in CORE_COLLECTION_NAMES:
                _ = db[col_name].name
            report["collections_accessible"] = True

            self.ensure_indexes()
            report["indexes_ready"] = True

            if include_rw_test:
                probe_col = db["_healthcheck_probes"]
                probe_id = f"probe-{uuid.uuid4().hex}"
                probe_doc = {"probe_id": probe_id, "created_at": datetime.now(timezone.utc)}
                try:
                    probe_col.insert_one(probe_doc)
                    fetched = probe_col.find_one({"probe_id": probe_id})
                    report["read_write_verified"] = bool(fetched and fetched.get("probe_id") == probe_id)
                finally:
                    probe_col.delete_many({"probe_id": probe_id})
                    if probe_col.count_documents({}) == 0:
                        probe_col.drop()

            report["connected"] = True
            return report
        except (ConfigurationError, ExternalServiceError) as exc:
            report["error"] = exc.message
            return report
        except PyMongoError as exc:
            safe_msg = redact_secrets(str(exc))
            code = getattr(exc, "code", None)
            logger.error("MongoDB health_check failed: type=%s code=%s details=%s", type(exc).__name__, code, safe_msg[:400])
            if isinstance(exc, OperationFailure) and (code in {18, 8000} or "auth" in safe_msg.lower()):
                report["error"] = "MongoDB authentication failed"
            elif isinstance(exc, (ServerSelectionTimeoutError, NetworkTimeout, ConnectionFailure)):
                report["error"] = "MongoDB server unreachable"
            else:
                report["error"] = f"MongoDB health check failed ({type(exc).__name__})"
            return report

    # ------------------------------------------------------------------
    # Users & Login History
    # ------------------------------------------------------------------

    def create_user(
        self,
        email: str,
        password_hash: str,
        full_name: str,
        mobile_number: str,
        auth_provider: str = "local",
        email_verified: bool = False,
    ) -> Dict[str, Any]:
        self.ensure_indexes()
        now = datetime.now(timezone.utc)
        cleaned_mobile = mobile_number.strip()
        user_doc = {
            "email": email.lower().strip(),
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
        try:
            result = self.db["users"].insert_one(user_doc)
        except DuplicateKeyError as exc:
            raise ConflictError("An account with this email already exists.") from exc
        except PyMongoError as exc:
            _raise_db_error("create_user", exc)

        user_doc["_id"] = result.inserted_id
        return _serialize_doc(user_doc)  # type: ignore[return-value]

    def get_user_by_google_id(self, google_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(google_id or "").strip()
        if not cleaned:
            return None
        try:
            doc = self.db["users"].find_one({"google_id": cleaned})
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_user_by_google_id", exc)

    def create_google_user(
        self,
        google_id: str,
        email: str,
        full_name: str,
        profile_picture: Optional[str] = None,
        email_verified: bool = True,
    ) -> Dict[str, Any]:
        """Insert a verified Google OAuth user without storing a local password."""
        self.ensure_indexes()
        cleaned_gid = str(google_id or "").strip()
        norm_email = email.lower().strip()
        now = datetime.now(timezone.utc)
        user_doc = {
            "google_id": cleaned_gid,
            "full_name": full_name.strip() or norm_email.split("@")[0],
            "email": norm_email,
            "mobile": None,
            "mobile_number": "",
            "mobile_verified": False,
            "profile_picture": profile_picture,
            "auth_provider": "google",
            "auth_providers": ["google"],
            "email_verified": bool(email_verified),
            "profile_completed": False,
            "is_active": True,
            "last_login_at": now,
            "created_at": now,
            "updated_at": now,
        }
        try:
            result = self.db["users"].insert_one(user_doc)
        except DuplicateKeyError as exc:
            msg = str(exc).lower()
            if "google_id" in msg:
                raise ConflictError("An account with this Google profile already exists.") from exc
            raise ConflictError("An account with this email already exists.") from exc
        except PyMongoError as exc:
            _raise_db_error("create_google_user", exc)

        user_doc["_id"] = result.inserted_id
        return _serialize_doc(user_doc)  # type: ignore[return-value]

    def link_google_account(
        self,
        *,
        user_id: str,
        google_id: str,
        profile_picture: Optional[str] = None,
        email_verified: bool = True,
    ) -> Dict[str, Any]:
        """
        Atomically associate a verified Google subject ID with an existing user document
        while preserving its _id, password_hash, profile fields, complaints, and creation timestamp.
        """
        self.ensure_indexes()
        cleaned_gid = str(google_id or "").strip()
        if not cleaned_gid:
            raise ConflictError("Invalid Google subject identifier.")

        oid: Any = ObjectId(user_id) if ObjectId.is_valid(str(user_id)) else str(user_id)
        try:
            existing_google_owner = self.db["users"].find_one({"google_id": cleaned_gid, "_id": {"$ne": oid}})
        except PyMongoError as exc:
            _raise_db_error("link_google_account_lookup", exc)
        if existing_google_owner is not None:
            raise ConflictError("This Google account is already linked to another CivicX account.")

        existing = self.get_user_by_id(str(user_id))
        if not existing:
            raise NotFoundError("User account not found.")

        current_gid = existing.get("google_id")
        if isinstance(current_gid, str) and current_gid.strip() and current_gid.strip() != cleaned_gid:
            raise ConflictError("This CivicX account is already linked to a different Google account.")

        providers: List[str] = []
        raw_providers = existing.get("auth_providers")
        if isinstance(raw_providers, list):
            for item in raw_providers:
                if isinstance(item, str) and item and item not in providers:
                    providers.append(item)
        if existing.get("password_hash") and "local" not in providers:
            providers.append("local")
        elif existing.get("auth_provider") and str(existing["auth_provider"]) not in providers:
            providers.append(str(existing["auth_provider"]))
        if "google" not in providers:
            providers.append("google")

        now = datetime.now(timezone.utc)
        update_set: Dict[str, Any] = {
            "google_id": cleaned_gid,
            "auth_providers": providers,
            "email_verified": bool(existing.get("email_verified") or email_verified),
            "updated_at": now,
            "last_login_at": now,
        }
        # Only populate profile_picture if the existing citizen record does not already have one
        if not existing.get("profile_picture") and profile_picture:
            update_set["profile_picture"] = profile_picture

        atomic_filter: Dict[str, Any] = {
            "_id": oid,
            "$or": [
                {"google_id": None},
                {"google_id": {"$exists": False}},
                {"google_id": ""},
                {"google_id": cleaned_gid},
            ],
        }
        try:
            updated = self.db["users"].find_one_and_update(
                atomic_filter,
                {"$set": update_set},
                return_document=True,
            )
        except DuplicateKeyError as exc:
            raise ConflictError("This Google account is already linked to another CivicX account.") from exc
        except PyMongoError as exc:
            _raise_db_error("link_google_account", exc)

        if not updated:
            raise ConflictError("Unable to link Google account because this record was modified concurrently.")
        return _serialize_doc(updated)  # type: ignore[return-value]

    def touch_google_provider_metadata(
        self,
        *,
        user_id: str,
        profile_picture: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Ensure existing Google users have normalized auth_providers without overwriting profile data."""
        oid: Any = ObjectId(user_id) if ObjectId.is_valid(str(user_id)) else str(user_id)
        existing = self.get_user_by_id(str(user_id))
        if not existing:
            return None
        providers = list(existing.get("auth_providers") or []) if isinstance(existing.get("auth_providers"), list) else []
        if existing.get("password_hash") and "local" not in providers:
            providers.append("local")
        if "google" not in providers:
            providers.append("google")

        patch: Dict[str, Any] = {}
        if providers != existing.get("auth_providers"):
            patch["auth_providers"] = providers
        if not existing.get("profile_picture") and profile_picture:
            patch["profile_picture"] = profile_picture
        if not existing.get("email_verified"):
            patch["email_verified"] = True
        if not patch:
            return existing

        try:
            updated = self.db["users"].find_one_and_update(
                {"_id": oid},
                {"$set": patch},
                return_document=True,
            )
            return _serialize_doc(updated) if updated else existing
        except PyMongoError:
            return existing

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        try:
            doc = self.db["users"].find_one({"email": email.lower().strip()})
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_user_by_email", exc)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = (
                {"_id": ObjectId(user_id)} if ObjectId.is_valid(user_id) else {"_id": user_id}
            )
            doc = self.db["users"].find_one(query)
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_user_by_id", exc)

    def update_user_profile(self, user_id: str, full_name: str, mobile_number: str) -> Dict[str, Any]:
        query: Dict[str, Any] = (
            {"_id": ObjectId(user_id)} if ObjectId.is_valid(user_id) else {"_id": user_id}
        )
        now = datetime.now(timezone.utc)
        try:
            updated = self.db["users"].find_one_and_update(
                query,
                {
                    "$set": {
                        "full_name": full_name.strip(),
                        "mobile": mobile_number.strip(),
                        "mobile_number": mobile_number.strip(),
                        "profile_completed": bool(full_name.strip() and mobile_number.strip()),
                        "updated_at": now,
                    }
                },
                return_document=True,
            )
        except PyMongoError as exc:
            _raise_db_error("update_user_profile", exc)
        if not updated:
            raise NotFoundError("User account not found.")
        return _serialize_doc(updated)  # type: ignore[return-value]

    def record_login(
        self,
        user_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        login_method: str = "local",
        status: str = "success",
    ) -> None:
        now = datetime.now(timezone.utc)
        try:
            self.db["login_history"].insert_one(
                {
                    "user_id": str(user_id),
                    "login_method": login_method,
                    "status": status,
                    "login_at": now,
                    "login_time": now,
                    "ip_address": ip_address,
                    "user_agent": (user_agent or "")[:200],
                }
            )
            if status == "success" and user_id:
                query: Dict[str, Any] = (
                    {"_id": ObjectId(user_id)} if ObjectId.is_valid(str(user_id)) else {"_id": user_id}
                )
                self.db["users"].update_one(query, {"$set": {"last_login_at": now}})
        except PyMongoError as exc:
            logger.warning("Could not record login history: %s (%s)", type(exc).__name__, redact_secrets(str(exc))[:200])

    def get_login_history(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        user_keys: List[Any] = [str(user_id)]
        if ObjectId.is_valid(str(user_id)):
            user_keys.append(ObjectId(str(user_id)))
        try:
            cursor = (
                self.db["login_history"]
                .find({"user_id": {"$in": user_keys}})
                .sort("login_time", DESCENDING)
                .limit(limit)
            )
            results: List[Dict[str, Any]] = []
            for doc in cursor:
                serialized = _serialize_doc(doc)
                if serialized is not None:
                    serialized["user_id"] = str(serialized.get("user_id", ""))
                    serialized.setdefault("login_method", "local")
                    serialized.setdefault("status", "success")
                    serialized.setdefault("login_at", serialized.get("login_time"))
                    results.append(serialized)
            return results
        except PyMongoError as exc:
            _raise_db_error("get_login_history", exc)

    # ------------------------------------------------------------------
    # Analysis Drafts (Review before Confirmation)
    # ------------------------------------------------------------------

    def save_analysis_draft(self, draft: Dict[str, Any]) -> Dict[str, Any]:
        self.ensure_indexes()
        try:
            self.db["analysis_drafts"].insert_one(dict(draft))
            return draft
        except PyMongoError as exc:
            _raise_db_error("save_analysis_draft", exc)

    def get_analysis_draft(self, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            doc = self.db["analysis_drafts"].find_one(
                {"analysis_id": analysis_id, "user_id": str(user_id)}
            )
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_analysis_draft", exc)

    def update_analysis_draft(self, analysis_id: str, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            doc = self.db["analysis_drafts"].find_one_and_update(
                {"analysis_id": analysis_id, "user_id": str(user_id)},
                {"$set": updates},
                return_document=True,
            )
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("update_analysis_draft", exc)

    def delete_analysis_draft(self, analysis_id: str, user_id: str) -> bool:
        try:
            res = self.db["analysis_drafts"].delete_one(
                {"analysis_id": analysis_id, "user_id": str(user_id)}
            )
            return res.deleted_count > 0
        except PyMongoError as exc:
            _raise_db_error("delete_analysis_draft", exc)

    # ------------------------------------------------------------------
    # Complaints & Duplicate Submission Protection
    # ------------------------------------------------------------------

    def find_duplicate_complaint(
        self,
        user_id: str,
        image_hash: str,
        authority_id: str,
        idempotency_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        try:
            if idempotency_key:
                by_key = self.db["complaints"].find_one(
                    {
                        "user_id": str(user_id),
                        "idempotency_key": idempotency_key,
                        "status": {"$ne": "Submission Failed"},
                    }
                )
                if by_key:
                    return _normalize_complaint_doc(by_key)

            doc = self.db["complaints"].find_one(
                {
                    "user_id": str(user_id),
                    "image_hash": image_hash,
                    "authority_id": authority_id,
                    "status": {"$ne": "Submission Failed"},
                }
            )
            return _normalize_complaint_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("find_duplicate_complaint", exc)

    def insert_complaint(self, complaint_data: Dict[str, Any]) -> Dict[str, Any]:
        self.ensure_indexes()
        payload = dict(complaint_data)
        try:
            result = self.db["complaints"].insert_one(payload)
        except DuplicateKeyError as exc:
            raise ConflictError("Duplicate complaint submission detected.") from exc
        except PyMongoError as exc:
            _raise_db_error("insert_complaint", exc)

        payload["_id"] = result.inserted_id
        return _normalize_complaint_doc(payload)  # type: ignore[return-value]

    def get_complaints_by_user(
        self,
        user_id: str,
        limit: Optional[int] = None,
        skip: int = 0,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = {"user_id": str(user_id)}
            if status_filter and status_filter.strip() and status_filter != "ALL":
                query["status"] = status_filter.strip()
            cursor = self.db["complaints"].find(query).sort("created_at", DESCENDING)
            if skip and skip > 0:
                cursor = cursor.skip(skip)
            if limit and limit > 0:
                cursor = cursor.limit(limit)
            return [_normalize_complaint_doc(doc) for doc in cursor if doc]  # type: ignore[misc]
        except PyMongoError as exc:
            _raise_db_error("get_complaints_by_user", exc)

    def _complaint_owner_filter(self, internal_complaint_id: str, user_id: str) -> Dict[str, Any]:
        id_filters: List[Dict[str, Any]] = [
            {"internal_complaint_id": internal_complaint_id},
            {"reference_number": internal_complaint_id},
        ]
        if ObjectId.is_valid(internal_complaint_id):
            id_filters.append({"_id": ObjectId(internal_complaint_id)})
        return {"$and": [{"user_id": str(user_id)}, {"$or": id_filters}]}

    def get_complaint_by_internal_id(self, internal_complaint_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        query = self._complaint_owner_filter(internal_complaint_id, user_id)
        for attempt in range(2):
            try:
                doc = self.db["complaints"].find_one(query)
                return _normalize_complaint_doc(doc)
            except (AutoReconnect, NetworkTimeout) as exc:
                if attempt == 0 and not self._is_mock_client():
                    time.sleep(0.2)
                    continue
                _raise_db_error("get_complaint_by_internal_id", exc)
            except PyMongoError as exc:
                _raise_db_error("get_complaint_by_internal_id", exc)
        return None

    def update_complaint_tracking(
        self,
        internal_complaint_id: str,
        user_id: str,
        updates: Dict[str, Any],
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        updates = dict(updates)
        updates["updated_at"] = datetime.now(timezone.utc)
        updates.pop("version", None)
        query = self._complaint_owner_filter(internal_complaint_id, user_id)
        if expected_version is not None:
            query = {"$and": [query, {"$or": [{"version": expected_version}, {"version": {"$exists": False}}]}]}
        try:
            doc = self.db["complaints"].find_one_and_update(
                query,
                {"$set": updates, "$inc": {"version": 1}},
                return_document=True,
            )
        except PyMongoError as exc:
            _raise_db_error("update_complaint_tracking", exc)
        if not doc:
            if expected_version is not None and self.get_complaint_by_internal_id(internal_complaint_id, user_id):
                raise ConflictError("Complaint record was updated concurrently. Please refresh and try again.")
            raise NotFoundError("Complaint not found.")
        return _normalize_complaint_doc(doc)  # type: ignore[return-value]

    def count_complaints_by_user(self, user_id: str, status_filter: Optional[str] = None) -> int:
        try:
            query: Dict[str, Any] = {"user_id": str(user_id)}
            if status_filter and status_filter.strip() and status_filter != "ALL":
                query["status"] = status_filter.strip()
            return int(self.db["complaints"].count_documents(query))
        except PyMongoError as exc:
            _raise_db_error("count_complaints_by_user", exc)

    def find_complaint_by_reference(self, reference_number: str) -> Optional[Dict[str, Any]]:
        cleaned = str(reference_number or "").strip()
        if not cleaned:
            return None
        try:
            doc = self.db["complaints"].find_one(
                {"$or": [{"reference_number": cleaned}, {"internal_complaint_id": cleaned}]}
            )
            return _normalize_complaint_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("find_complaint_by_reference", exc)

    def find_complaint_by_government_id(self, government_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(government_id or "").strip()
        if not cleaned:
            return None
        try:
            doc = self.db["complaints"].find_one(
                {"$or": [{"government_id": cleaned}, {"citizen_provided_official_id": cleaned}]}
            )
            return _normalize_complaint_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("find_complaint_by_government_id", exc)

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
        """Privacy-preserving duplicate search using MongoDB 2dsphere index and perceptual hash."""
        self.ensure_indexes()
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        matches: List[Dict[str, Any]] = []
        try:
            cursor = self.db["complaints"].find(
                {
                    "sector": sector,
                    "created_at": {"$gte": cutoff},
                    "status": {"$ne": "Submission Failed"},
                    "location.geo": {
                        "$nearSphere": {
                            "$geometry": {"type": "Point", "coordinates": [float(longitude), float(latitude)]},
                            "$maxDistance": float(radius_meters),
                        }
                    },
                },
                {"internal_complaint_id": 1, "reference_number": 1, "status": 1, "created_at": 1, "latitude": 1, "longitude": 1, "image_phash": 1},
            ).limit(10)
            for doc in cursor:
                cid = doc.get("internal_complaint_id")
                if exclude_complaint_id and cid == exclude_complaint_id:
                    continue
                matches.append(doc)
        except PyMongoError as exc:
            logger.debug("Geospatial duplicate query fallback (%s)", type(exc).__name__)

        phash_match = False
        if image_phash:
            try:
                phash_doc = self.db["complaints"].find_one(
                    {"image_phash": image_phash, "sector": sector, "status": {"$ne": "Submission Failed"}},
                    {"internal_complaint_id": 1, "status": 1, "created_at": 1, "latitude": 1, "longitude": 1},
                )
                if phash_doc and (not exclude_complaint_id or phash_doc.get("internal_complaint_id") != exclude_complaint_id):
                    phash_match = True
                    if all(m.get("internal_complaint_id") != phash_doc.get("internal_complaint_id") for m in matches):
                        matches.append(phash_doc)
            except PyMongoError:
                pass

        min_distance: Optional[float] = None
        for m in matches:
            lat2, lon2 = m.get("latitude"), m.get("longitude")
            if isinstance(lat2, (int, float)) and isinstance(lon2, (int, float)):
                d_lat = math.radians(float(lat2) - float(latitude))
                d_lon = math.radians(float(lon2) - float(longitude))
                a = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(float(latitude))) * math.cos(math.radians(float(lat2))) * math.sin(d_lon / 2) ** 2
                dist = 6371000.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))
                if min_distance is None or dist < min_distance:
                    min_distance = round(dist, 1)

        latest = max((m.get("created_at") for m in matches if m.get("created_at")), default=None)
        return {
            "has_similar": len(matches) > 0,
            "similar_count": len(matches),
            "min_distance_meters": min_distance,
            "same_image_match": phash_match,
            "latest_reported_at": latest.isoformat() if hasattr(latest, "isoformat") else None,
            "sample_status": matches[0].get("status") if matches else None,
        }

    # ------------------------------------------------------------------
    # Submissions, Append-Only Status History & Audit Logs
    # ------------------------------------------------------------------

    def next_submission_attempt_number(self, complaint_id: str, user_id: str) -> int:
        try:
            count = self.db["submissions"].count_documents(
                {"complaint_id": str(complaint_id), "user_id": str(user_id)}
            )
            return int(count) + 1
        except PyMongoError as exc:
            logger.warning("Could not count submission attempts: %s", type(exc).__name__)
            return 1

    def record_submission_attempt(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        self.ensure_indexes()
        payload = dict(entry)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["submissions"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except DuplicateKeyError as exc:
            raise ConflictError("Duplicate submission idempotency key.") from exc
        except PyMongoError as exc:
            _raise_db_error("record_submission_attempt", exc)

    def list_submissions_for_complaint(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        try:
            cursor = (
                self.db["submissions"]
                .find({"complaint_id": str(complaint_id), "user_id": str(user_id)})
                .sort("created_at", DESCENDING)
            )
            return [s for s in (_serialize_doc(d) for d in cursor) if s is not None]
        except PyMongoError as exc:
            _raise_db_error("list_submissions_for_complaint", exc)

    def append_status_history(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(entry)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["status_history"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            logger.warning("Could not append status history: %s", type(exc).__name__)
            return payload

    def get_status_history(self, complaint_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = {"complaint_id": str(complaint_id)}
            if user_id:
                query["$or"] = [{"user_id": str(user_id)}, {"user_id": {"$exists": False}}]
            cursor = self.db["status_history"].find(query).sort("created_at", ASCENDING)
            return [s for s in (_serialize_doc(d) for d in cursor) if s is not None]
        except PyMongoError as exc:
            _raise_db_error("get_status_history", exc)

    def record_audit_log(self, entry: Dict[str, Any]) -> None:
        payload = dict(entry)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            self.db["audit_logs"].insert_one(payload)
        except PyMongoError as exc:
            logger.warning("Audit log write skipped: %s", type(exc).__name__)

    # ------------------------------------------------------------------
    # Reference Collections: States, Cities, Authorities, Integrations & Docs
    # ------------------------------------------------------------------

    def list_states(self) -> List[Dict[str, Any]]:
        try:
            docs = [_serialize_doc(d) for d in self.db["states"].find({"active": True}).sort("name", ASCENDING)]
            return [d for d in docs if d is not None]
        except PyMongoError as exc:
            _raise_db_error("list_states", exc)

    def list_cities(self, state_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = {"active": True}
            if state_id:
                query["state_id"] = state_id
            docs = [_serialize_doc(d) for d in self.db["cities"].find(query).sort("name", ASCENDING)]
            return [d for d in docs if d is not None]
        except PyMongoError as exc:
            _raise_db_error("list_cities", exc)

    def list_integrations_catalog(self) -> List[Dict[str, Any]]:
        try:
            docs = [_serialize_doc(d) for d in self.db["integrations"].find({}).sort("name", ASCENDING)]
            return [d for d in docs if d is not None]
        except PyMongoError as exc:
            _raise_db_error("list_integrations_catalog", exc)

    def list_authorities_catalog(self) -> List[Dict[str, Any]]:
        try:
            docs = [_serialize_doc(d) for d in self.db["authorities"].find({}).sort("name", ASCENDING)]
            return [d for d in docs if d is not None]
        except PyMongoError as exc:
            _raise_db_error("list_authorities_catalog", exc)

    def upsert_knowledge_document(self, doc_meta: Dict[str, Any]) -> None:
        if self._is_mock_client():
            return
        try:
            doc_id = doc_meta.get("_id") or f"kdoc_{doc_meta.get('authority_id')}_{doc_meta.get('title')}".lower().replace(" ", "_")
            now = datetime.now(timezone.utc)
            payload = dict(doc_meta)
            payload["_id"] = doc_id
            payload["last_verified_at"] = now
            self.db["knowledge_documents"].update_one(
                {"_id": doc_id},
                {"$set": payload, "$setOnInsert": {"indexed_at": now}},
                upsert=True,
            )
        except PyMongoError as exc:
            logger.warning("Knowledge doc metadata sync skipped: %s", type(exc).__name__)

    def list_knowledge_documents(self, authority_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = {"authority_id": authority_id} if authority_id else {}
            docs = [_serialize_doc(d) for d in self.db["knowledge_documents"].find(query)]
            return [d for d in docs if d is not None]
        except PyMongoError as exc:
            _raise_db_error("list_knowledge_documents", exc)

    # ------------------------------------------------------------------
    # Images, Emails, Threads, Notifications, Agent Runs & Feedback
    # ------------------------------------------------------------------

    def record_complaint_image(self, image_doc: Dict[str, Any]) -> Dict[str, Any]:
        self.ensure_indexes()
        payload = dict(image_doc)
        payload.setdefault("uploaded_at", datetime.now(timezone.utc))
        try:
            res = self.db["complaint_images"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            logger.warning("Complaint image metadata insert skipped: %s", type(exc).__name__)
            return payload

    def record_duplicate_report(self, entry: Dict[str, Any]) -> None:
        payload = dict(entry)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            self.db["duplicate_reports"].insert_one(payload)
        except PyMongoError as exc:
            logger.warning("Duplicate report link skipped: %s", type(exc).__name__)

    def has_email_message(self, gmail_message_id: str) -> bool:
        try:
            return self.db["email_messages"].count_documents({"gmail_message_id": str(gmail_message_id)}, limit=1) > 0
        except PyMongoError:
            return False

    def find_email_by_rfc_message_id(self, rfc_message_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(rfc_message_id or "").strip()
        if not cleaned:
            return None
        try:
            return _serialize_doc(self.db["email_messages"].find_one({"rfc_message_id": cleaned}))
        except PyMongoError:
            return None

    def record_email_message(self, msg_doc: Dict[str, Any]) -> Dict[str, Any]:
        self.ensure_indexes()
        payload = dict(msg_doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["email_messages"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except DuplicateKeyError as exc:
            raise ConflictError("Email message already processed.") from exc
        except PyMongoError as exc:
            _raise_db_error("record_email_message", exc)

    def list_email_messages_for_complaint(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        try:
            cursor = (
                self.db["email_messages"]
                .find({"complaint_id": str(complaint_id), "user_id": str(user_id)})
                .sort("received_at", DESCENDING)
            )
            return [m for m in (_serialize_doc(d) for d in cursor) if m is not None]
        except PyMongoError as exc:
            _raise_db_error("list_email_messages_for_complaint", exc)

    def list_pending_review_emails(self, user_id: str) -> List[Dict[str, Any]]:
        try:
            cursor = (
                self.db["email_messages"]
                .find({"user_id": str(user_id), "processing_status": "queued_for_review"})
                .sort("received_at", DESCENDING)
            )
            return [m for m in (_serialize_doc(d) for d in cursor) if m is not None]
        except PyMongoError as exc:
            _raise_db_error("list_pending_review_emails", exc)

    def upsert_email_thread(self, thread_doc: Dict[str, Any]) -> None:
        self.ensure_indexes()
        tid = str(thread_doc.get("thread_id") or "").strip()
        if not tid:
            return
        now = datetime.now(timezone.utc)
        payload = dict(thread_doc)
        payload["updated_at"] = now
        try:
            self.db["email_threads"].update_one(
                {"thread_id": tid},
                {"$set": payload, "$setOnInsert": {"created_at": now}},
                upsert=True,
            )
        except PyMongoError as exc:
            logger.warning("Email thread upsert warning: %s", type(exc).__name__)

    def get_email_thread(self, thread_id: str) -> Optional[Dict[str, Any]]:
        cleaned = str(thread_id or "").strip()
        if not cleaned:
            return None
        try:
            return _serialize_doc(self.db["email_threads"].find_one({"thread_id": cleaned}))
        except PyMongoError:
            return None

    def record_agent_run(self, run_doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(run_doc)
        payload.setdefault("started_at", datetime.now(timezone.utc))
        try:
            res = self.db["agent_runs"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            logger.warning("Agent run log skipped: %s", type(exc).__name__)
            return payload

    def update_agent_run(self, run_id: str, patch: Dict[str, Any]) -> None:
        try:
            query = {"_id": ObjectId(run_id)} if ObjectId.is_valid(str(run_id)) else {"run_id": str(run_id)}
            self.db["agent_runs"].update_one(query, {"$set": dict(patch)})
        except PyMongoError as exc:
            logger.warning("Agent run update skipped: %s", type(exc).__name__)

    def list_agent_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        try:
            cursor = self.db["agent_runs"].find({}).sort("started_at", DESCENDING).limit(limit)
            return [r for r in (_serialize_doc(d) for d in cursor) if r is not None]
        except PyMongoError:
            return []

    def create_notification(self, notif_doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        self.ensure_indexes()
        payload = dict(notif_doc)
        payload.setdefault("read", False)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["notifications"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)
        except DuplicateKeyError:
            return None
        except PyMongoError as exc:
            logger.warning("Notification insert skipped: %s", type(exc).__name__)
            return None

    def list_notifications(self, user_id: str, limit: int = 30, unread_only: bool = False) -> List[Dict[str, Any]]:
        try:
            query: Dict[str, Any] = {"user_id": str(user_id)}
            if unread_only:
                query["read"] = False
            cursor = self.db["notifications"].find(query).sort("created_at", DESCENDING).limit(limit)
            return [n for n in (_serialize_doc(d) for d in cursor) if n is not None]
        except PyMongoError as exc:
            _raise_db_error("list_notifications", exc)

    def mark_notification_read(self, notification_id: str, user_id: str) -> bool:
        try:
            id_filter: Dict[str, Any] = (
                {"$or": [{"_id": ObjectId(notification_id)}, {"notification_id": notification_id}]}
                if ObjectId.is_valid(notification_id)
                else {"notification_id": notification_id}
            )
            res = self.db["notifications"].update_one(
                {"user_id": str(user_id), **id_filter},
                {"$set": {"read": True, "read_at": datetime.now(timezone.utc)}},
            )
            return res.modified_count > 0 or res.matched_count > 0
        except PyMongoError as exc:
            _raise_db_error("mark_notification_read", exc)

    def mark_all_notifications_read(self, user_id: str) -> int:
        try:
            res = self.db["notifications"].update_many(
                {"user_id": str(user_id), "read": False},
                {"$set": {"read": True, "read_at": datetime.now(timezone.utc)}},
            )
            return int(res.modified_count)
        except PyMongoError as exc:
            _raise_db_error("mark_all_notifications_read", exc)

    def create_follow_up_task(self, task_doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(task_doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["follow_up_tasks"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            _raise_db_error("create_follow_up_task", exc)

    def list_follow_up_tasks(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        try:
            cursor = (
                self.db["follow_up_tasks"]
                .find({"complaint_id": str(complaint_id), "user_id": str(user_id)})
                .sort("created_at", DESCENDING)
            )
            return [t for t in (_serialize_doc(d) for d in cursor) if t is not None]
        except PyMongoError as exc:
            _raise_db_error("list_follow_up_tasks", exc)

    def save_resolution_feedback(self, feedback_doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(feedback_doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self.db["resolution_feedback"].insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            _raise_db_error("save_resolution_feedback", exc)

    def list_resolution_feedback(self, complaint_id: str, user_id: str) -> List[Dict[str, Any]]:
        try:
            cursor = (
                self.db["resolution_feedback"]
                .find({"complaint_id": str(complaint_id), "user_id": str(user_id)})
                .sort("created_at", DESCENDING)
            )
            return [f for f in (_serialize_doc(d) for d in cursor) if f is not None]
        except PyMongoError as exc:
            _raise_db_error("list_resolution_feedback", exc)

    def get_system_config(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            return _serialize_doc(self.db["system_config"].find_one({"_id": key}))
        except PyMongoError:
            return None

    def set_system_config(self, key: str, value: Dict[str, Any]) -> None:
        try:
            payload = dict(value)
            payload["_id"] = key
            payload["updated_at"] = datetime.now(timezone.utc)
            self.db["system_config"].update_one({"_id": key}, {"$set": payload}, upsert=True)
        except PyMongoError as exc:
            logger.warning("System config write warning for %s: %s", key, type(exc).__name__)

    def revoke_token(self, jti: str, user_id: str, expires_at: datetime) -> None:
        if not jti:
            return
        try:
            self.ensure_indexes()
            self.db["revoked_tokens"].update_one(
                {"jti": jti},
                {"$set": {"jti": jti, "user_id": str(user_id), "expires_at": expires_at, "revoked_at": datetime.now(timezone.utc)}},
                upsert=True,
            )
        except PyMongoError as exc:
            logger.warning("Token revocation skipped: %s", type(exc).__name__)

    def is_token_revoked(self, jti: Optional[str]) -> bool:
        if not jti:
            return False
        try:
            return self.db["revoked_tokens"].count_documents({"jti": str(jti)}, limit=1) > 0
        except PyMongoError:
            return False

    # ------------------------------------------------------------------
    # Per-User Gmail OAuth Connections & Scoped Complaint Tracking Queries
    # ------------------------------------------------------------------
    def upsert_gmail_connection(self, connection_doc: Dict[str, Any]) -> Dict[str, Any]:
        uid = str(connection_doc["user_id"])
        now = datetime.now(timezone.utc)
        payload = {k: v for k, v in dict(connection_doc).items() if v is not None}
        payload["user_id"] = uid
        if payload.get("gmail_email"):
            payload["gmail_email"] = str(payload["gmail_email"]).strip().lower()
        payload.setdefault("connection_status", "connected")
        payload.setdefault("connected_at", now)
        payload["updated_at"] = now
        try:
            self.ensure_indexes()
            existing = self.db["gmail_connections"].find_one({"user_id": uid})
            if existing and existing.get("encrypted_refresh_token") and not payload.get("encrypted_refresh_token"):
                payload["encrypted_refresh_token"] = existing["encrypted_refresh_token"]
            if existing and existing.get("connected_at") and "connected_at" not in connection_doc:
                payload["connected_at"] = existing["connected_at"]
            self.db["gmail_connections"].update_one(
                {"user_id": uid},
                {"$set": payload},
                upsert=True,
            )
            doc = self.db["gmail_connections"].find_one({"user_id": uid})
            return _serialize_doc(doc)  # type: ignore[return-value]
        except PyMongoError as exc:
            _raise_db_error("upsert_gmail_connection", exc)

    def get_gmail_connection(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            doc = self.db["gmail_connections"].find_one({"user_id": str(user_id)})
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_gmail_connection", exc)

    def get_gmail_connection_by_email(self, gmail_email: str) -> Optional[Dict[str, Any]]:
        cleaned = str(gmail_email or "").strip().lower()
        if not cleaned:
            return None
        try:
            doc = self.db["gmail_connections"].find_one({"gmail_email": cleaned})
            return _serialize_doc(doc)
        except PyMongoError as exc:
            _raise_db_error("get_gmail_connection_by_email", exc)

    def update_gmail_connection_tokens(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        cleaned = dict(updates)
        cleaned["updated_at"] = datetime.now(timezone.utc)
        try:
            self.db["gmail_connections"].update_one({"user_id": str(user_id)}, {"$set": cleaned})
            return self.get_gmail_connection(str(user_id))
        except PyMongoError as exc:
            _raise_db_error("update_gmail_connection_tokens", exc)

    def delete_gmail_connection(self, user_id: str) -> bool:
        try:
            res = self.db["gmail_connections"].delete_one({"user_id": str(user_id)})
            return res.deleted_count > 0
        except PyMongoError as exc:
            _raise_db_error("delete_gmail_connection", exc)

    def list_active_gmail_connections(self) -> List[Dict[str, Any]]:
        try:
            cursor = self.db["gmail_connections"].find(
                {"connection_status": {"$in": ["connected", "active"]}}
            )
            return [c for c in (_serialize_doc(d) for d in cursor) if c is not None]
        except PyMongoError as exc:
            _raise_db_error("list_active_gmail_connections", exc)

    def list_active_email_tracked_complaints(
        self,
        user_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        terminal_statuses = ["closed", "citizen_confirmed_resolution", "rejected"]
        query: Dict[str, Any] = {
            "internal_status": {"$nin": terminal_statuses},
            "$or": [
                {"submission_method": "official_email"},
                {"gmail_thread_id": {"$type": "string", "$ne": ""}},
                {"is_demo": True},
            ],
        }
        if user_id:
            query["user_id"] = str(user_id)
        projection = {
            "rag_sources": 0,
            "visual_evidence": 0,
            "generated_complaint": 0,
            "image_metadata": 0,
            "eligible_authorities": 0,
            "ambiguity_info": 0,
            "duplicate_warning": 0,
        }
        try:
            cursor = self.db["complaints"].find(query, projection).sort("updated_at", DESCENDING).limit(max(1, limit))
            return [c for c in (_normalize_complaint_doc(d) for d in cursor) if c is not None]
        except PyMongoError as exc:
            _raise_db_error("list_active_email_tracked_complaints", exc)

    def delete_user_account_and_data(self, user_id: str) -> Dict[str, int]:
        uid = str(user_id)
        try:
            gmail_res = self.db["gmail_connections"].delete_many({"user_id": uid})
            drafts_res = self.db["analysis_drafts"].delete_many({"user_id": uid})
            notifs_res = self.db["notifications"].delete_many({"user_id": uid})
            hist_res = self.db["login_history"].delete_many({"user_id": uid})
            threads_res = self.db["email_threads"].delete_many({"user_id": uid})
            msgs_res = self.db["email_messages"].delete_many({"user_id": uid})
            complaints_res = self.db["complaints"].delete_many({"user_id": uid})
            user_oid = ObjectId(uid) if ObjectId.is_valid(uid) else uid
            user_res = self.db["users"].delete_one({"_id": user_oid})
            return {
                "users_deleted": int(user_res.deleted_count),
                "gmail_connections_deleted": int(gmail_res.deleted_count),
                "complaints_deleted": int(complaints_res.deleted_count),
                "email_messages_deleted": int(msgs_res.deleted_count),
                "email_threads_deleted": int(threads_res.deleted_count),
                "drafts_deleted": int(drafts_res.deleted_count),
                "notifications_deleted": int(notifs_res.deleted_count),
                "login_history_deleted": int(hist_res.deleted_count),
            }
        except PyMongoError as exc:
            _raise_db_error("delete_user_account_and_data", exc)

    def get_user_preferences(self, user_id: str) -> Dict[str, Any]:
        defaults = {
            "language": "en",
            "push_enabled": True,
            "email_updates_enabled": True,
            "resolution_alerts_enabled": True,
            "gmail_expiry_alerts_enabled": True,
        }
        try:
            oid = ObjectId(str(user_id)) if ObjectId.is_valid(str(user_id)) else str(user_id)
            doc = self.db["users"].find_one({"_id": oid}, {"preferences": 1})
            prefs = (doc or {}).get("preferences") or {}
            return {**defaults, **{k: v for k, v in prefs.items() if k in defaults}}
        except PyMongoError as exc:
            _raise_db_error("get_user_preferences", exc)

    def update_user_preferences(self, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = self.get_user_preferences(user_id)
        allowed = {"language", "push_enabled", "email_updates_enabled", "resolution_alerts_enabled", "gmail_expiry_alerts_enabled"}
        merged = {**current, **{k: v for k, v in updates.items() if k in allowed and v is not None}}
        try:
            oid = ObjectId(str(user_id)) if ObjectId.is_valid(str(user_id)) else str(user_id)
            self.db["users"].update_one(
                {"_id": oid},
                {"$set": {"preferences": merged, "updated_at": datetime.now(timezone.utc)}},
            )
            return merged
        except PyMongoError as exc:
            _raise_db_error("update_user_preferences", exc)

    def register_device_token(self, user_id: str, fcm_token: str, platform: str = "android") -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        cleaned_token = str(fcm_token or "").strip()
        try:
            oid = ObjectId(str(user_id)) if ObjectId.is_valid(str(user_id)) else str(user_id)
            self.db["users"].update_one(
                {"_id": oid},
                {
                    "$pull": {"device_tokens": {"token": cleaned_token}},
                },
            )
            self.db["users"].update_one(
                {"_id": oid},
                {
                    "$push": {
                        "device_tokens": {
                            "$each": [{"token": cleaned_token, "platform": platform, "updated_at": now}],
                            "$slice": -5,
                        }
                    },
                    "$set": {"updated_at": now},
                },
            )
            return {"registered": True, "platform": platform}
        except PyMongoError as exc:
            _raise_db_error("register_device_token", exc)

    def unregister_device_token(self, user_id: str, fcm_token: str) -> bool:
        cleaned_token = str(fcm_token or "").strip()
        try:
            oid = ObjectId(str(user_id)) if ObjectId.is_valid(str(user_id)) else str(user_id)
            res = self.db["users"].update_one(
                {"_id": oid},
                {"$pull": {"device_tokens": {"token": cleaned_token}}},
            )
            return res.modified_count > 0
        except PyMongoError as exc:
            _raise_db_error("unregister_device_token", exc)
