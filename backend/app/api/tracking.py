from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends

from app.agents.gmail_tracking_agent import run_gmail_tracking_cycle
from app.authority.registry import AuthorityRegistry
from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.database.mongodb import MongoRepository
from app.dependencies import get_authority_registry, get_current_user, get_repository


router = APIRouter(prefix="/api/tracking", tags=["Tracking"])


def _serialize_dates(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    serialized: List[Dict[str, Any]] = []
    for item in items:
        copy = dict(item)
        for field in ("created_at", "submitted_at", "received_at", "started_at", "completed_at"):
            val = copy.get(field)
            if hasattr(val, "isoformat"):
                copy[field] = val.isoformat()
        serialized.append(copy)
    return serialized


@router.post("/check-updates")
def check_gmail_updates(
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Manually trigger one locked run of the LangGraph Gmail Complaint Tracking Agent for the signed-in citizen."""
    if not settings.has_gmail_oauth_config:
        return {
            "status": "gmail_not_configured",
            "gmail_connected": False,
            "message": (
                "Per-user Gmail OAuth client credentials (GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET) "
                "are not configured on the server. No Gmail threads were polled."
            ),
            "updates_applied": 0,
            "queued_for_review": 0,
        }
    conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
    if not conn or str(conn.get("connection_status") or "").lower() not in {"connected", "active"}:
        return {
            "status": "gmail_not_connected",
            "gmail_connected": False,
            "message": "Your Gmail account is not connected. Connect Gmail in your Profile to enable automatic reply tracking.",
            "updates_applied": 0,
            "queued_for_review": 0,
        }
    result = run_gmail_tracking_cycle(
        settings=settings,
        repo=repo,
        target_user_id=current_user["id"],
        trigger=f"manual:{current_user['id']}",
    )
    result["gmail_connected"] = True
    return result


@router.get("/{internal_complaint_id}")
def get_tracking_status(
    internal_complaint_id: str,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    registry: AuthorityRegistry = Depends(get_authority_registry),
):
    """Return latest stored tracking status, timeline, email evidence, and capability metadata."""
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    adapter = registry.get(complaint["authority_id"])
    last_sync = complaint.get("last_status_sync_at")
    history: List[Dict[str, Any]] = []
    submissions: List[Dict[str, Any]] = []
    emails: List[Dict[str, Any]] = []
    feedback: List[Dict[str, Any]] = []
    follow_ups: List[Dict[str, Any]] = []
    if hasattr(repo, "get_status_history"):
        try:
            history = _serialize_dates(repo.get_status_history(complaint["internal_complaint_id"], current_user["id"]))
        except Exception:
            history = []
    if hasattr(repo, "list_submissions_for_complaint"):
        try:
            submissions = _serialize_dates(repo.list_submissions_for_complaint(complaint["internal_complaint_id"], current_user["id"]))
        except Exception:
            submissions = []
    if hasattr(repo, "list_email_messages_for_complaint"):
        try:
            emails = _serialize_dates(repo.list_email_messages_for_complaint(complaint["internal_complaint_id"], current_user["id"]))
        except Exception:
            emails = []
    if hasattr(repo, "list_resolution_feedback"):
        try:
            feedback = _serialize_dates(repo.list_resolution_feedback(complaint["internal_complaint_id"], current_user["id"]))
        except Exception:
            feedback = []
    if hasattr(repo, "list_follow_up_tasks"):
        try:
            follow_ups = _serialize_dates(repo.list_follow_up_tasks(complaint["internal_complaint_id"], current_user["id"]))
        except Exception:
            follow_ups = []

    return {
        "internal_complaint_id": complaint["internal_complaint_id"],
        "reference_number": complaint.get("reference_number") or complaint["internal_complaint_id"],
        "government_id": complaint.get("government_id"),
        "citizen_provided_official_id": complaint.get("citizen_provided_official_id"),
        "authority_id": complaint["authority_id"],
        "authority_name": complaint["authority_name"],
        "submission_method": complaint["submission_method"],
        "app_mode": complaint.get("app_mode", "demo"),
        "is_simulated": bool(complaint.get("is_simulated", False)),
        "status": complaint["status"],
        "internal_status": complaint.get("internal_status"),
        "lifecycle_stage": complaint.get("lifecycle_stage") or complaint.get("internal_status"),
        "official_status": complaint.get("official_status"),
        "government_status": complaint.get("government_status"),
        "work_completion_percentage": complaint.get("work_completion_percentage"),
        "expected_completion_date": complaint.get("expected_completion_date"),
        "latest_email_summary": complaint.get("latest_email_summary"),
        "latest_email_evidence": complaint.get("latest_email_evidence") or [],
        "supports_status_retrieval": adapter.metadata.supports_status_retrieval,
        "authority_portal_url": complaint.get("authority_portal_url"),
        "handoff_instructions": complaint.get("handoff_instructions"),
        "last_status_sync_at": last_sync.isoformat() if hasattr(last_sync, "isoformat") else last_sync,
        "status_history": history,
        "submissions": submissions,
        "email_messages": emails,
        "resolution_feedback": feedback,
        "follow_up_tasks": follow_ups,
    }


@router.post("/{internal_complaint_id}/sync")
def sync_tracking_status(
    internal_complaint_id: str,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """
    Synchronize complaint status legitimately with the target authority adapter.
    Appends verified status changes to append-only status_history; never fabricates statuses.
    """
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    adapter = registry.get(complaint["authority_id"])
    sync_outcome = adapter.fetch_status(
        government_id=complaint.get("government_id") or "",
        user=current_user,
        settings=settings,
    )

    now = datetime.now(timezone.utc)
    updates: Dict[str, Any] = {
        "last_status_sync_at": now,
    }
    if sync_outcome.official_status_normalized:
        updates["official_status"] = sync_outcome.official_status_normalized

    # Preserve AWAITING_CITIZEN_ACTION or SUBMISSION_FAILED unless a genuine government status was retrieved
    if sync_outcome.government_status is not None or complaint.get("government_id"):
        updates["status"] = sync_outcome.status.value
        updates["government_status"] = sync_outcome.government_status or complaint.get("government_status")

    updated = repo.update_complaint_tracking(
        internal_complaint_id=complaint["internal_complaint_id"],
        user_id=current_user["id"],
        updates=updates,
    )

    if hasattr(repo, "append_status_history"):
        try:
            repo.append_status_history(
                {
                    "complaint_id": complaint["internal_complaint_id"],
                    "user_id": current_user["id"],
                    "status_type": "official" if sync_outcome.government_status else "sync_check",
                    "previous_status": complaint.get("official_status") or complaint["status"],
                    "new_status": sync_outcome.official_status_normalized or updated["status"],
                    "source": complaint["authority_id"],
                    "official_status_raw": sync_outcome.official_status_raw or sync_outcome.government_status,
                    "verified": bool(sync_outcome.government_status),
                    "remarks": sync_outcome.message,
                    "created_at": now,
                }
            )
        except Exception:
            pass

    if hasattr(repo, "record_audit_log"):
        try:
            repo.record_audit_log(
                {
                    "user_id": current_user["id"],
                    "action": "tracking_synced",
                    "resource_type": "complaint",
                    "resource_id": complaint["internal_complaint_id"],
                    "details": {"supported": sync_outcome.supported, "official_status": updated.get("official_status")},
                }
            )
        except Exception:
            pass

    return {
        "internal_complaint_id": updated["internal_complaint_id"],
        "reference_number": updated.get("reference_number") or updated["internal_complaint_id"],
        "government_id": updated.get("government_id"),
        "authority_id": updated["authority_id"],
        "authority_name": updated["authority_name"],
        "status": updated["status"],
        "internal_status": updated.get("internal_status"),
        "official_status": updated.get("official_status"),
        "government_status": updated.get("government_status"),
        "supports_status_retrieval": sync_outcome.supported,
        "sync_message": sync_outcome.message,
        "details": sync_outcome.details,
        "last_status_sync_at": now.isoformat(),
    }
