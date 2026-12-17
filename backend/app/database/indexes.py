from contextvars import ContextVar
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from pymongo import ASCENDING, DESCENDING, GEOSPHERE
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)
_ACTIVE_INDEX_CACHE: ContextVar[Optional[Dict[str, Dict[str, Any]]]] = ContextVar("_ACTIVE_INDEX_CACHE", default=None)


CORE_COLLECTION_NAMES: Tuple[str, ...] = (
    "users",
    "login_history",
    "complaints",
    "complaint_images",
    "analysis_drafts",
    "states",
    "cities",
    "jurisdictions",
    "sectors",
    "categories",
    "authorities",
    "authority_rules",
    "integrations",
    "submissions",
    "status_history",
    "email_messages",
    "email_threads",
    "agent_runs",
    "notifications",
    "follow_up_tasks",
    "resolution_feedback",
    "knowledge_documents",
    "duplicate_reports",
    "audit_logs",
    "system_config",
    "revoked_tokens",
    "gmail_connections",
)


def detect_duplicate_values(collection: Any, field: str) -> List[Any]:
    """
    Safely check for duplicate string values before creating a unique index.
    Never deletes existing records automatically.
    """
    try:
        pipeline = [
            {"$match": {field: {"$type": "string", "$ne": ""}}},
            {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
            {"$match": {"count": {"$gt": 1}}},
            {"$limit": 10},
        ]
        dups = list(collection.aggregate(pipeline))
        return [d.get("_id") for d in dups]
    except Exception as exc:
        logger.debug("Duplicate check skipped on %s.%s (%s)", getattr(collection, "name", "?"), field, exc)
        return []


def _normalize_filter_doc(val: Any) -> Any:
    if isinstance(val, dict):
        return {str(k): _normalize_filter_doc(v) for k, v in sorted(val.items())}
    if isinstance(val, list):
        return [_normalize_filter_doc(item) for item in val]
    return val


def _normalize_index_keys(keys: List[Tuple[str, Any]]) -> List[Tuple[str, Any]]:
    return [(str(k), int(v) if isinstance(v, (int, float)) else v) for k, v in keys]


def _existing_index_info(
    collection: Any,
    cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    active_cache = cache if cache is not None else _ACTIVE_INDEX_CACHE.get()
    if active_cache is None:
        try:
            info = collection.index_information()
            return info if isinstance(info, dict) else {}
        except Exception:
            return {}
    cname = str(getattr(collection, "name", id(collection)))
    if cname not in active_cache:
        try:
            info = collection.index_information()
            active_cache[cname] = info if isinstance(info, dict) else {}
        except Exception:
            active_cache[cname] = {}
    return active_cache[cname]


def _has_equivalent_index(
    collection: Any,
    keys: List[Tuple[str, Any]],
    name: Optional[str] = None,
    unique: bool = False,
    partial_filter: Optional[Dict[str, Any]] = None,
    expire_after_seconds: Optional[int] = None,
    cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> bool:
    info = _existing_index_info(collection, cache)
    if name and name in info:
        return True
    target_keys = _normalize_index_keys(keys)
    target_partial = _normalize_filter_doc(partial_filter) if partial_filter is not None else None
    for idx_spec in info.values():
        if not isinstance(idx_spec, dict):
            continue
        raw_keys = idx_spec.get("key") or []
        if _normalize_index_keys(list(raw_keys)) != target_keys:
            continue
        if bool(unique) != bool(idx_spec.get("unique", False)):
            continue
        if expire_after_seconds is not None and idx_spec.get("expireAfterSeconds") != expire_after_seconds:
            continue
        existing_partial = (
            _normalize_filter_doc(dict(idx_spec["partialFilterExpression"]))
            if idx_spec.get("partialFilterExpression") is not None
            else None
        )
        if target_partial != existing_partial:
            continue
        return True
    return False


def _safe_unique_index(
    collection: Any,
    keys: List[Tuple[str, Any]],
    name: str,
    partial_filter: Dict[str, Any],
    duplicate_field: str | None = None,
    conflicts: List[str] | None = None,
    index_cache: Dict[str, Dict[str, Any]] | None = None,
) -> bool:
    if _has_equivalent_index(
        collection,
        keys=keys,
        name=name,
        unique=True,
        partial_filter=partial_filter,
        cache=index_cache,
    ):
        return True
    if duplicate_field:
        dups = detect_duplicate_values(collection, duplicate_field)
        if dups:
            msg = f"Duplicate values detected in {getattr(collection, 'name', '?')}.{duplicate_field}; skipping automatic deletion."
            logger.warning("%s sample_count=%d", msg, len(dups))
            if conflicts is not None:
                conflicts.append(msg)
            return False
    try:
        collection.create_index(
            keys,
            name=name,
            unique=True,
            partialFilterExpression=partial_filter,
        )
        info = _existing_index_info(collection, index_cache)
        info[name] = {
            "key": _normalize_index_keys(keys),
            "unique": True,
            "partialFilterExpression": partial_filter,
        }
        return True
    except PyMongoError as exc:
        logger.warning("Index creation warning for %s: %s", name, type(exc).__name__)
        if conflicts is not None:
            conflicts.append(f"{name}: {type(exc).__name__}")
        return False


def _safe_index(
    collection: Any,
    keys: List[Tuple[str, Any]],
    name: str | None = None,
    conflicts: List[str] | None = None,
    index_cache: Dict[str, Dict[str, Any]] | None = None,
    **kwargs: Any,
) -> bool:
    expire_sec = kwargs.get("expireAfterSeconds")
    partial_filter = kwargs.get("partialFilterExpression")
    if _has_equivalent_index(
        collection,
        keys=keys,
        name=name,
        unique=bool(kwargs.get("unique", False)),
        partial_filter=partial_filter,
        expire_after_seconds=expire_sec,
        cache=index_cache,
    ):
        return True
    try:
        if name:
            collection.create_index(keys, name=name, **kwargs)
        else:
            collection.create_index(keys, **kwargs)
        info = _existing_index_info(collection, index_cache)
        if name:
            info[name] = {"key": _normalize_index_keys(keys), **kwargs}
        return True
    except PyMongoError as exc:
        logger.warning("Non-fatal index sync warning on %s (%s): %s", getattr(collection, "name", "?"), name or keys, type(exc).__name__)
        if conflicts is not None:
            conflicts.append(f"{name or keys}: {type(exc).__name__}")
        return False


def ensure_all_indexes(db: Any) -> Dict[str, Any]:
    """
    Create indexes across all CivicX collections deterministically and idempotently.
    Uses partialFilterExpression on nullable fields so legacy records never trigger E11000.
    """
    token = _ACTIVE_INDEX_CACHE.set({})
    try:
        return _ensure_all_indexes_impl(db)
    finally:
        _ACTIVE_INDEX_CACHE.reset(token)


def _ensure_all_indexes_impl(db: Any) -> Dict[str, Any]:
    conflicts: List[str] = []

    users = db["users"]
    login_history = db["login_history"]
    complaints = db["complaints"]
    drafts = db["analysis_drafts"]
    states = db["states"]
    cities = db["cities"]
    sectors = db["sectors"]
    categories = db["categories"]
    authorities = db["authorities"]
    authority_rules = db["authority_rules"]
    integrations = db["integrations"]
    submissions = db["submissions"]
    status_history = db["status_history"]
    knowledge_documents = db["knowledge_documents"]
    audit_logs = db["audit_logs"]

    # Users
    _safe_unique_index(
        users,
        [("email", ASCENDING)],
        name="users_email_unique_idx",
        partial_filter={"email": {"$type": "string"}},
        duplicate_field="email",
        conflicts=conflicts,
    )
    _safe_unique_index(
        users,
        [("google_id", ASCENDING)],
        name="users_google_id_unique_idx",
        partial_filter={"google_id": {"$type": "string"}},
        duplicate_field="google_id",
        conflicts=conflicts,
    )

    # Login history (preserve default user_id_1_login_time_-1 already present in Atlas)
    _safe_index(login_history, [("user_id", ASCENDING), ("login_time", DESCENDING)], conflicts=conflicts)
    _safe_index(login_history, [("user_id", ASCENDING), ("login_at", DESCENDING)], name="login_history_user_at_idx", conflicts=conflicts)

    # Complaints (preserve default user_id_1_created_at_-1 already present in Atlas)
    _safe_unique_index(
        complaints,
        [("internal_complaint_id", ASCENDING)],
        name="complaints_internal_id_unique_idx",
        partial_filter={"internal_complaint_id": {"$type": "string"}},
        duplicate_field="internal_complaint_id",
        conflicts=conflicts,
    )
    _safe_unique_index(
        complaints,
        [("reference_number", ASCENDING)],
        name="complaints_reference_number_unique_idx",
        partial_filter={"reference_number": {"$type": "string"}},
        duplicate_field="reference_number",
        conflicts=conflicts,
    )
    _safe_index(complaints, [("user_id", ASCENDING), ("created_at", DESCENDING)], conflicts=conflicts)
    _safe_index(complaints, [("user_id", ASCENDING), ("internal_status", ASCENDING)], name="complaints_user_internal_status_idx", conflicts=conflicts)
    _safe_index(complaints, [("authority_id", ASCENDING), ("created_at", DESCENDING)], name="complaints_authority_created_idx", conflicts=conflicts)
    _safe_index(
        complaints,
        [("user_id", ASCENDING), ("image_hash", ASCENDING), ("authority_id", ASCENDING)],
        name="user_image_authority_idx",
        conflicts=conflicts,
    )
    _safe_unique_index(
        complaints,
        [("user_id", ASCENDING), ("idempotency_key", ASCENDING)],
        name="complaints_user_idempotency_unique_idx",
        partial_filter={"idempotency_key": {"$type": "string"}},
        conflicts=conflicts,
    )
    _safe_index(complaints, [("location.geo", GEOSPHERE)], name="complaints_geo_2dsphere_idx", conflicts=conflicts)

    # Drafts (preserve default created_at_1 TTL index name on Atlas)
    _safe_unique_index(
        drafts,
        [("analysis_id", ASCENDING)],
        name="drafts_analysis_id_unique_idx",
        partial_filter={"analysis_id": {"$type": "string"}},
        duplicate_field="analysis_id",
        conflicts=conflicts,
    )
    _safe_index(drafts, [("created_at", ASCENDING)], expireAfterSeconds=86400, conflicts=conflicts)

    # Geography, Taxonomy, Authorities & Integrations
    _safe_index(states, [("name", ASCENDING)], name="states_name_idx", conflicts=conflicts)
    _safe_index(cities, [("state_id", ASCENDING), ("name", ASCENDING)], name="cities_state_name_idx", conflicts=conflicts)
    _safe_index(sectors, [("name", ASCENDING)], name="sectors_name_idx", conflicts=conflicts)
    _safe_index(categories, [("sector_id", ASCENDING), ("active", ASCENDING)], name="categories_sector_active_idx", conflicts=conflicts)
    _safe_index(categories, [("keywords", ASCENDING)], name="categories_keywords_idx", conflicts=conflicts)

    _safe_index(authorities, [("active", ASCENDING), ("verification_status", ASCENDING)], name="authorities_active_verified_idx", conflicts=conflicts)
    _safe_index(authorities, [("state_ids", ASCENDING)], name="authorities_states_idx", conflicts=conflicts)
    _safe_index(authorities, [("supported_sectors", ASCENDING)], name="authorities_sectors_idx", conflicts=conflicts)

    _safe_index(
        authority_rules,
        [("state_id", ASCENDING), ("sector_id", ASCENDING), ("active", ASCENDING), ("priority", DESCENDING)],
        name="rules_state_sector_priority_idx",
        conflicts=conflicts,
    )
    _safe_index(authority_rules, [("city_id", ASCENDING), ("sector_id", ASCENDING)], name="rules_city_sector_idx", conflicts=conflicts)

    _safe_index(integrations, [("adapter_key", ASCENDING)], name="integrations_adapter_idx", conflicts=conflicts)
    _safe_index(integrations, [("access_status", ASCENDING), ("enabled", ASCENDING)], name="integrations_status_enabled_idx", conflicts=conflicts)

    # Submissions & Tracking History
    _safe_index(submissions, [("complaint_id", ASCENDING), ("created_at", DESCENDING)], name="submissions_complaint_created_idx", conflicts=conflicts)
    _safe_unique_index(
        submissions,
        [("idempotency_key", ASCENDING)],
        name="submissions_idempotency_unique_idx",
        partial_filter={"idempotency_key": {"$type": "string"}},
        duplicate_field="idempotency_key",
        conflicts=conflicts,
    )
    _safe_index(submissions, [("status", ASCENDING), ("integration_id", ASCENDING)], name="submissions_status_integration_idx", conflicts=conflicts)

    _safe_index(status_history, [("complaint_id", ASCENDING), ("created_at", ASCENDING)], name="status_history_complaint_time_idx", conflicts=conflicts)

    # RAG Document Metadata & Audit Logs
    _safe_index(knowledge_documents, [("authority_id", ASCENDING), ("integration_id", ASCENDING)], name="knowledge_docs_auth_integ_idx", conflicts=conflicts)
    _safe_index(knowledge_documents, [("checksum", ASCENDING)], name="knowledge_docs_checksum_idx", conflicts=conflicts)

    _safe_index(audit_logs, [("user_id", ASCENDING), ("created_at", DESCENDING)], name="audit_logs_user_created_idx", conflicts=conflicts)
    _safe_index(audit_logs, [("action", ASCENDING), ("created_at", DESCENDING)], name="audit_logs_action_created_idx", conflicts=conflicts)

    # Complaint Images, Jurisdictions, Email Tracking, Agent Runs, Notifications & Resolution Feedback
    _safe_index(db["complaint_images"], [("complaint_id", ASCENDING), ("uploaded_at", DESCENDING)], name="complaint_images_cid_idx", conflicts=conflicts)
    _safe_index(db["complaint_images"], [("user_id", ASCENDING), ("image_phash", ASCENDING)], name="complaint_images_phash_idx", conflicts=conflicts)
    _safe_index(complaints, [("image_phash", ASCENDING), ("sector", ASCENDING)], name="complaints_phash_sector_idx", conflicts=conflicts)

    _safe_index(db["jurisdictions"], [("state_id", ASCENDING), ("jurisdiction_type", ASCENDING)], name="jurisdictions_state_type_idx", conflicts=conflicts)

    _safe_unique_index(
        db["email_messages"],
        [("gmail_message_id", ASCENDING)],
        name="email_messages_gmail_id_unique_idx",
        partial_filter={"gmail_message_id": {"$type": "string"}},
        duplicate_field="gmail_message_id",
        conflicts=conflicts,
    )
    _safe_index(db["email_messages"], [("complaint_id", ASCENDING), ("received_at", DESCENDING)], name="email_messages_complaint_idx", conflicts=conflicts)
    _safe_index(db["email_messages"], [("gmail_thread_id", ASCENDING)], name="email_messages_thread_idx", conflicts=conflicts)

    _safe_unique_index(
        db["email_threads"],
        [("thread_id", ASCENDING)],
        name="email_threads_id_unique_idx",
        partial_filter={"thread_id": {"$type": "string"}},
        duplicate_field="thread_id",
        conflicts=conflicts,
    )
    _safe_index(db["email_threads"], [("complaint_id", ASCENDING)], name="email_threads_complaint_idx", conflicts=conflicts)

    _safe_index(db["agent_runs"], [("agent_name", ASCENDING), ("started_at", DESCENDING)], name="agent_runs_started_idx", conflicts=conflicts)

    _safe_unique_index(
        db["notifications"],
        [("user_id", ASCENDING), ("dedup_key", ASCENDING)],
        name="notifications_user_dedup_unique_idx",
        partial_filter={"dedup_key": {"$type": "string"}},
        conflicts=conflicts,
    )
    _safe_index(db["notifications"], [("user_id", ASCENDING), ("read", ASCENDING), ("created_at", DESCENDING)], name="notifications_user_read_idx", conflicts=conflicts)

    _safe_index(db["follow_up_tasks"], [("complaint_id", ASCENDING), ("status", ASCENDING)], name="followup_complaint_status_idx", conflicts=conflicts)
    _safe_index(db["resolution_feedback"], [("complaint_id", ASCENDING), ("created_at", DESCENDING)], name="resolution_feedback_cid_idx", conflicts=conflicts)
    _safe_index(db["duplicate_reports"], [("complaint_id", ASCENDING)], name="duplicate_reports_cid_idx", conflicts=conflicts)

    _safe_unique_index(
        db["revoked_tokens"],
        [("jti", ASCENDING)],
        name="revoked_tokens_jti_unique_idx",
        partial_filter={"jti": {"$type": "string"}},
        conflicts=conflicts,
    )
    _safe_index(db["revoked_tokens"], [("expires_at", ASCENDING)], name="revoked_tokens_ttl_idx", expireAfterSeconds=0, conflicts=conflicts)

    _safe_unique_index(
        db["gmail_connections"],
        [("user_id", ASCENDING)],
        name="gmail_connections_user_unique_idx",
        partial_filter={"user_id": {"$type": "string"}},
        conflicts=conflicts,
    )
    _safe_index(
        db["gmail_connections"],
        [("gmail_email", ASCENDING)],
        name="gmail_connections_email_idx",
        conflicts=conflicts,
    )
    _safe_index(
        db["gmail_connections"],
        [("connection_status", ASCENDING), ("last_sync_at", ASCENDING)],
        name="gmail_connections_status_sync_idx",
        conflicts=conflicts,
    )

    return {"ok": len(conflicts) == 0, "conflicts": conflicts}
