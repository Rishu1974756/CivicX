from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query

from app.core.exceptions import NotFoundError
from app.database.mongodb import MongoRepository
from app.dependencies import get_current_user, get_repository

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def _serialize_notifications(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for n in items:
        copy = dict(n)
        for field in ("created_at", "read_at"):
            val = copy.get(field)
            if hasattr(val, "isoformat"):
                copy[field] = val.isoformat()
        out.append(copy)
    return out


@router.get("")
def list_my_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Return deduplicated in-app notifications for the authenticated citizen."""
    if not hasattr(repo, "list_notifications"):
        return {"notifications": [], "unread_count": 0}
    items = _serialize_notifications(repo.list_notifications(current_user["id"], limit=limit, unread_only=unread_only))
    all_unread = repo.list_notifications(current_user["id"], limit=100, unread_only=True)
    return {
        "notifications": items,
        "unread_count": len(all_unread),
    }


@router.post("/{notification_id}/read")
def mark_notification_as_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Mark one citizen notification as read."""
    if not hasattr(repo, "mark_notification_read") or not repo.mark_notification_read(notification_id, current_user["id"]):
        raise NotFoundError("Notification not found.")
    return {"marked_read": True, "id": notification_id}


@router.post("/read-all")
def mark_all_as_read(
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Mark all notifications for the current citizen as read."""
    count = repo.mark_all_notifications_read(current_user["id"]) if hasattr(repo, "mark_all_notifications_read") else 0
    return {"marked_count": count}
