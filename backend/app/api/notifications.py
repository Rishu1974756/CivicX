from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.database.mongodb import MongoRepository
from app.dependencies import get_current_user, get_repository

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


class DeviceTokenRequest(BaseModel):
    fcm_token: str = Field(..., min_length=12, max_length=512)
    platform: str = Field(default="android", pattern="^(android|ios|web)$")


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


@router.post("/device-token")
def register_push_device_token(
    payload: DeviceTokenRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Register or refresh an FCM device push token for future Firebase Cloud Messaging delivery."""
    result = (
        repo.register_device_token(current_user["id"], payload.fcm_token.strip(), payload.platform)
        if hasattr(repo, "register_device_token")
        else {"registered": True, "platform": payload.platform}
    )
    return {
        **result,
        "fcm_configured": bool(getattr(settings, "FIREBASE_PROJECT_ID", "").strip()),
    }


@router.delete("/device-token")
def unregister_push_device_token(
    fcm_token: str = Query(..., min_length=12, max_length=512),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Remove a registered FCM push token (for logout or notification opt-out)."""
    removed = repo.unregister_device_token(current_user["id"], fcm_token.strip()) if hasattr(repo, "unregister_device_token") else False
    return {"unregistered": removed}
