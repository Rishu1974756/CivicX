from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pymongo import UpdateOne
from pymongo.errors import PyMongoError

from app.ai.taxonomy import CANONICAL_ISSUES, CANONICAL_SECTORS
from app.authority.registry import build_default_registry
from app.core.config import PROJECT_ROOT, Settings
from app.database.seeds.india_geo import INDIA_MAJOR_CITIES, INDIA_STATES_AND_UTS, resolve_state_record

logger = logging.getLogger(__name__)

_LEGACY_TO_INTERNAL_STATUS = {
    "Open": "prepared",
    "Prepared": "prepared",
    "In Progress": "registered",
    "Submitted": "registered",
    "Submission Failed": "failed",
    "Awaiting Citizen Action": "portal_handoff",
    "Government Status Unavailable": "registered",
    "Government Assigned": "registered",
    "Government Resolved": "registered",
    "Government Rejected": "registered",
    "Resolved": "registered",
    "Rejected": "registered",
}

_LEGACY_TO_OFFICIAL_STATUS = {
    "Government Assigned": "assigned",
    "Government Resolved": "resolved",
    "Resolved": "resolved",
    "Government Rejected": "rejected",
    "Rejected": "rejected",
}


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _migration_001_users_schema_enrichment(db: Any, settings: Settings) -> Dict[str, Any]:
    """Enrich user records with non-destructive profile_completed/mobile_verified/is_active/last_login_at fields."""
    users = db["users"]
    updated = 0
    for doc in users.find({}):
        patch: Dict[str, Any] = {}
        if "mobile_verified" not in doc:
            patch["mobile_verified"] = False
        if "is_active" not in doc:
            patch["is_active"] = True
        if "auth_provider" not in doc:
            patch["auth_provider"] = "google" if doc.get("google_id") else "local"
        if "profile_completed" not in doc:
            has_mobile = bool(str(doc.get("mobile") or doc.get("mobile_number") or "").strip())
            patch["profile_completed"] = bool(str(doc.get("full_name") or "").strip() and has_mobile)
        if "last_login_at" not in doc:
            patch["last_login_at"] = doc.get("updated_at") or doc.get("created_at") or datetime.now(timezone.utc)
        if "mobile" not in doc and doc.get("mobile_number") is not None:
            patch["mobile"] = doc.get("mobile_number") or None
        if patch:
            users.update_one({"_id": doc["_id"]}, {"$set": patch})
            updated += 1
    return {"users_updated": updated}


def _migration_002_complaints_geojson_and_status(db: Any, settings: Settings) -> Dict[str, Any]:
    """Backfill reference_number, internal_status, official_status, and 2dsphere GeoJSON safely."""
    complaints = db["complaints"]
    updated = 0
    for doc in complaints.find({}):
        patch: Dict[str, Any] = {}
        internal_id = doc.get("internal_complaint_id")
        if not doc.get("reference_number"):
            patch["reference_number"] = internal_id or f"CIVICX-LEGACY-{str(doc['_id'])[-8:].upper()}"
        if not doc.get("internal_status"):
            status_val = str(doc.get("status") or "Prepared")
            gov_id = doc.get("government_id")
            if status_val == "Open":
                patch["internal_status"] = "registered" if gov_id else "prepared"
            else:
                patch["internal_status"] = _LEGACY_TO_INTERNAL_STATUS.get(status_val, "prepared")
        if "official_status" not in doc:
            status_val = str(doc.get("status") or "")
            patch["official_status"] = _LEGACY_TO_OFFICIAL_STATUS.get(status_val)

        lat = doc.get("latitude")
        lon = doc.get("longitude")
        if "location" not in doc and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            if -90.0 <= float(lat) <= 90.0 and -180.0 <= float(lon) <= 180.0 and (float(lat) != 0.0 or float(lon) != 0.0):
                state_name = doc.get("state")
                state_rec = resolve_state_record(state_name)
                patch["location"] = {
                    "country": "India",
                    "state_id": state_rec["_id"] if state_rec else None,
                    "state": state_name,
                    "city": doc.get("city"),
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "accuracy_meters": doc.get("gps_accuracy"),
                    "address": doc.get("address") or "",
                    "geo": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                }

        if "confirmation" not in doc:
            confirmed = str(doc.get("status") or "") != "Prepared"
            patch["confirmation"] = {
                "confirmed": confirmed,
                "confirmed_at": doc.get("created_at") if confirmed else None,
                "confirmed_version": 1,
            }

        if patch:
            complaints.update_one({"_id": doc["_id"]}, {"$set": patch})
            updated += 1
    return {"complaints_updated": updated}


def _migration_003_geo_taxonomy_registry_seed(db: Any, settings: Settings) -> Dict[str, Any]:
    """Idempotently populate verified states, cities, sectors, categories, authorities, rules, integrations & docs."""
    now = datetime.now(timezone.utc)

    # 1. States (28 States + 8 UTs)
    db["states"].bulk_write(
        [UpdateOne({"_id": st["_id"]}, {"$set": st}, upsert=True) for st in INDIA_STATES_AND_UTS],
        ordered=False,
    )

    # 2. Cities seed
    db["cities"].bulk_write(
        [UpdateOne({"_id": city["_id"]}, {"$setOnInsert": city}, upsert=True) for city in INDIA_MAJOR_CITIES],
        ordered=False,
    )

    # 3. Sectors & Categories from verified taxonomy
    db["sectors"].bulk_write(
        [
            UpdateOne(
                {"_id": sector_id},
                {"$set": {"_id": sector_id, "name": sector.label, "description": sector.description, "active": True}},
                upsert=True,
            )
            for sector_id, sector in CANONICAL_SECTORS.items()
        ],
        ordered=False,
    )

    db["categories"].bulk_write(
        [
            UpdateOne(
                {"_id": issue_id},
                {
                    "$set": {
                        "_id": issue_id,
                        "sector_id": issue.sector,
                        "name": issue.label,
                        "description": issue.description,
                        "keywords": sorted({issue.id.replace("_", " "), issue.label.lower()}),
                        "active": True,
                    }
                },
                upsert=True,
            )
            for issue_id, issue in CANONICAL_ISSUES.items()
        ],
        ordered=False,
    )

    # 4. Authorities, Authority Rules & Integrations from verified registry
    registry = build_default_registry()
    authorities_ops: List[UpdateOne] = []
    rules_ops: List[UpdateOne] = []
    integrations_ops: List[UpdateOne] = []

    for adapter in registry.list_adapters():
        meta = adapter.metadata
        is_configured = adapter.is_configured(settings)
        state_ids: List[str] = []
        for s_name in meta.states:
            if s_name.upper() == "ALL":
                state_ids.append("ALL")
            else:
                matched = resolve_state_record(s_name)
                state_ids.append(matched["_id"] if matched else s_name)

        integration_id = meta.authority_id
        access_status = (
            "authorized"
            if (meta.submission_method.value == "official_api" and is_configured)
            else "approval_required"
            if meta.submission_method.value == "official_api"
            else "documented_awaiting_authorization"
            if getattr(adapter, "access_status", None) == "documented_awaiting_authorization"
            else "portal_only"
            if meta.submission_method.value == "official_portal_handoff"
            else "email_accepted"
        )

        authorities_ops.append(
            UpdateOne(
                {"_id": meta.authority_id},
                {
                    "$set": {
                        "_id": meta.authority_id,
                        "name": meta.authority_name,
                        "authority_level": meta.level,
                        "country": "India",
                        "state_ids": state_ids,
                        "states": list(meta.states),
                        "city_ids": [],
                        "cities": list(meta.cities),
                        "jurisdiction_ids": [],
                        "supported_sectors": list(meta.supported_sectors),
                        "supported_categories": list(meta.category_mappings.keys()),
                        "official_website": meta.official_portal_url,
                        "official_portal_url": meta.official_portal_url,
                        "integration_ids": [integration_id],
                        "verification_status": "verified",
                        "source_urls": [doc for doc in [meta.official_documentation_ref, meta.official_portal_url] if doc],
                        "last_verified_at": now,
                        "active": True,
                    }
                },
                upsert=True,
            )
        )

        integrations_ops.append(
            UpdateOne(
                {"_id": integration_id},
                {
                    "$set": {
                        "_id": integration_id,
                        "name": meta.authority_name,
                        "adapter_key": integration_id,
                        "submission_methods": [meta.submission_method.value],
                        "authentication_type": meta.auth_requirements.auth_type,
                        "credential_reference": ",".join(meta.auth_requirements.env_vars),
                        "supports_image": meta.image_requirements.required or meta.image_requirements.requires_public_url,
                        "supports_gps": meta.gps_requirements.required,
                        "supports_tracking": meta.supports_status_retrieval,
                        "access_status": access_status,
                        "verification_status": "documented" if meta.official_documentation_ref else "verified",
                        "documentation_url": meta.official_portal_url,
                        "enabled": is_configured,
                        "updated_at": now,
                    }
                },
                upsert=True,
            )
        )

        for state_id in state_ids:
            for sector_id in meta.supported_sectors:
                rule_id = f"rule_{meta.authority_id}_{state_id}_{sector_id}"
                rules_ops.append(
                    UpdateOne(
                        {"_id": rule_id},
                        {
                            "$set": {
                                "_id": rule_id,
                                "state_id": state_id,
                                "city_id": None,
                                "sector_id": sector_id,
                                "category_ids": [
                                    issue_id for issue_id, c in meta.category_mappings.items() if c.sector == sector_id
                                ],
                                "authority_id": meta.authority_id,
                                "priority": meta.priority,
                                "verification_status": "verified",
                                "source_url": meta.official_portal_url,
                                "active": True,
                            }
                        },
                        upsert=True,
                    )
                )

    if authorities_ops:
        db["authorities"].bulk_write(authorities_ops, ordered=False)
    if integrations_ops:
        db["integrations"].bulk_write(integrations_ops, ordered=False)
    if rules_ops:
        db["authority_rules"].bulk_write(rules_ops, ordered=False)
    integrations_col = db["integrations"]

    # 5. Documented future / disabled platform placeholders (never pretend live API works)
    integrations_col.update_one(
        {"_id": "digit_pgr"},
        {
            "$set": {
                "_id": "digit_pgr",
                "name": "eGov DIGIT PGR (OpenAPI v2 Reference)",
                "adapter_key": "digit_pgr",
                "submission_methods": ["official_api"],
                "authentication_type": "oauth_bearer_token",
                "credential_reference": "DIGIT_PGR_BASE_URL,DIGIT_PGR_TENANT_ID,DIGIT_PGR_AUTH_TOKEN",
                "supports_image": True,
                "supports_gps": True,
                "supports_tracking": True,
                "access_status": "sandbox_available" if settings.has_digit_pgr_config else "approval_required",
                "verification_status": "documented",
                "documentation_url": "https://docs.digit.org/",
                "enabled": bool(settings.DIGIT_PGR_ENABLED and settings.has_digit_pgr_config),
                "updated_at": now,
            }
        },
        upsert=True,
    )
    integrations_col.update_one(
        {"_id": "official_email_dispatch"},
        {
            "$set": {
                "_id": "official_email_dispatch",
                "name": "Verified Official Grievance Email Channel",
                "adapter_key": "email_adapter",
                "submission_methods": ["email"],
                "authentication_type": "smtp_tls",
                "credential_reference": "SMTP_HOST,SMTP_USERNAME,SMTP_PASSWORD,SMTP_FROM_EMAIL",
                "supports_image": True,
                "supports_gps": True,
                "supports_tracking": False,
                "access_status": "email_accepted" if settings.has_smtp_config else "disabled",
                "verification_status": "verified",
                "documentation_url": None,
                "enabled": bool(settings.EMAIL_DISPATCH_ENABLED and settings.has_smtp_config),
                "updated_at": now,
            }
        },
        upsert=True,
    )

    # 6. Knowledge documents metadata
    from app.rag.knowledge_base import DEFAULT_KNOWLEDGE_MANIFEST

    kd_col = db["knowledge_documents"]
    knowledge_root = Path(settings.KNOWLEDGE_DIR) if settings.KNOWLEDGE_DIR else (PROJECT_ROOT / "data" / "knowledge")
    for item in DEFAULT_KNOWLEDGE_MANIFEST:
        doc_path = knowledge_root / item["filename"]
        checksum = _file_sha256(doc_path) if doc_path.exists() else "missing"
        doc_id = f"kdoc_{item['authority_id']}_{item['filename']}".lower().replace(" ", "_")
        kd_col.update_one(
            {"_id": doc_id},
            {
                "$set": {
                    "_id": doc_id,
                    "title": item["filename"],
                    "authority_id": item["authority_id"],
                    "integration_id": item["authority_id"],
                    "source_url": item.get("source_url") or str(item["filename"]),
                    "document_type": item["document_type"],
                    "state_id": item.get("state_id"),
                    "version": item.get("version", "1.0"),
                    "checksum": checksum,
                    "verification_status": "verified" if doc_path.exists() else "missing",
                    "last_verified_at": now,
                },
                "$setOnInsert": {"chunk_count": 0, "indexed_at": now},
            },
            upsert=True,
        )

    return {
        "states": len(INDIA_STATES_AND_UTS),
        "cities": len(INDIA_MAJOR_CITIES),
        "sectors": len(CANONICAL_SECTORS),
        "categories": len(CANONICAL_ISSUES),
        "authorities": len(registry.list_adapters()),
    }


def _migration_004_users_auth_providers_backfill(db: Any, settings: Settings) -> Dict[str, Any]:
    """Backfill auth_providers array safely on existing users while preserving credentials and ObjectIds."""
    users = db["users"]
    updated = 0
    for doc in users.find({}):
        providers: List[str] = []
        raw_existing = doc.get("auth_providers")
        if isinstance(raw_existing, list):
            for p in raw_existing:
                if isinstance(p, str) and p and p not in providers:
                    providers.append(p)
        if doc.get("password_hash") and "local" not in providers:
            providers.append("local")
        if doc.get("google_id") and "google" not in providers:
            providers.append("google")
        if not providers:
            providers.append(str(doc.get("auth_provider") or "local"))

        if doc.get("auth_providers") != providers:
            users.update_one({"_id": doc["_id"]}, {"$set": {"auth_providers": providers}})
            updated += 1
    return {"users_updated": updated}


_MIGRATIONS: List[tuple[str, str, Callable[[Any, Settings], Dict[str, Any]]]] = [
    ("001_users_schema_enrichment", "Backfill profile_completed, mobile_verified, is_active, last_login_at", _migration_001_users_schema_enrichment),
    ("002_complaints_geojson_and_status", "Backfill reference_number, internal_status, official_status, and 2dsphere GeoJSON", _migration_002_complaints_geojson_and_status),
    ("003_geo_taxonomy_registry_seed", "Idempotently seed states, cities, sectors, categories, authorities, rules, integrations & docs", _migration_003_geo_taxonomy_registry_seed),
    ("004_users_auth_providers_backfill", "Backfill auth_providers array safely on existing users without altering credentials or IDs", _migration_004_users_auth_providers_backfill),
]


def run_all_migrations(db: Any, settings: Settings, force_resync_reference: bool = False) -> Dict[str, Any]:
    """
    Execute pending schema migrations safely and idempotently.
    Reference seed migration (003) runs safely via upserts whenever newly added or forced.
    """
    migrations_col = db["schema_migrations"]
    applied_ids = {doc["_id"] for doc in migrations_col.find({}, {"_id": 1})}
    executed: List[Dict[str, Any]] = []

    for mig_id, description, fn in _MIGRATIONS:
        already = mig_id in applied_ids
        if already and not (force_resync_reference and mig_id == "003_geo_taxonomy_registry_seed"):
            continue
        try:
            summary = fn(db, settings)
            now = datetime.now(timezone.utc)
            migrations_col.update_one(
                {"_id": mig_id},
                {
                    "$set": {
                        "_id": mig_id,
                        "description": description,
                        "applied_at": now,
                        "summary": summary,
                    }
                },
                upsert=True,
            )
            executed.append({"migration_id": mig_id, "summary": summary})
        except PyMongoError as exc:
            logger.error("Migration %s failed: %s", mig_id, type(exc).__name__)
            raise

    return {"executed": executed, "total_tracked": len(applied_ids) + len([e for e in executed if e["migration_id"] not in applied_ids])}
