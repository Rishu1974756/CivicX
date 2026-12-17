import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import time
from typing import Any, Dict, Optional

import requests

from app.core.config import Settings
from app.core.exceptions import ConfigurationError, ExternalServiceError
from app.core.image_utils import ValidatedImage


logger = logging.getLogger(__name__)

CLOUDINARY_FOLDERS = {
    "complaint_original": "civicx/complaints/original",
    "complaint_resolution": "civicx/complaints/resolution",
    "profile": "civicx/profiles",
    "temporary": "civicx/temporary",
    "demo": "civicx/demo",
}


def build_optimized_thumbnail_url(secure_url: Optional[str], width: int = 480, height: int = 360) -> Optional[str]:
    """Build a bandwidth-optimized Cloudinary transformation URL without breaking non-Cloudinary URLs."""
    url = str(secure_url or "").strip()
    if not url:
        return None
    marker = "/image/upload/"
    if "res.cloudinary.com" in url and marker in url:
        return url.replace(marker, f"{marker}c_fill,w_{width},h_{height},q_auto,f_auto/", 1)
    return url


@dataclass(frozen=True)
class CloudinaryUploadResult:
    """Structured Cloudinary upload metadata safe for persistence in MongoDB."""

    provider: str = "cloudinary"
    asset_id: Optional[str] = None
    public_id: str = ""
    secure_url: str = ""
    format: str = ""
    width: Optional[int] = None
    height: Optional[int] = None
    size_bytes: int = 0
    access_type: str = "restricted"
    uploaded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_metadata_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "asset_id": self.asset_id,
            "public_id": self.public_id,
            "secure_url": self.secure_url,
            "format": self.format,
            "width": self.width,
            "height": self.height,
            "size_bytes": self.size_bytes,
            "access_type": self.access_type,
            "uploaded_at": self.uploaded_at,
        }


def _sign_cloudinary_params(params: Dict[str, Any], api_secret: str) -> str:
    """Compute Cloudinary SHA-1 parameter signature for sorted non-empty upload/destroy parameters."""
    filtered = {k: v for k, v in params.items() if v is not None and str(v) != "" and k not in {"file", "api_key", "resource_type"}}
    serialized = "&".join(f"{k}={filtered[k]}" for k in sorted(filtered.keys()))
    return hashlib.sha1(f"{serialized}{api_secret}".encode("utf-8")).hexdigest()


def build_signed_delivery_url(
    public_id: str,
    settings: Settings,
    image_format: str = "jpg",
    delivery_type: str = "authenticated",
) -> str:
    """Generate a Cloudinary signed delivery URL for authenticated/restricted citizen photo assets."""
    cloud_name = settings.CLOUDINARY_CLOUD_NAME.strip()
    api_secret = settings.CLOUDINARY_API_SECRET.strip()
    if not cloud_name or not api_secret:
        raise ConfigurationError("Cloudinary configuration required for signed URL generation.")
    clean_id = public_id.lstrip("/")
    to_sign = f"{clean_id}.{image_format}{api_secret}"
    sig_bytes = hashlib.sha1(to_sign.encode("utf-8")).digest()
    url_sig = base64.urlsafe_b64encode(sig_bytes).decode("ascii")[:8]
    return f"https://res.cloudinary.com/{cloud_name}/image/{delivery_type}/s--{url_sig}--/{clean_id}.{image_format}"


def _require_cloudinary_creds(settings: Settings) -> tuple[str, str, str]:
    cloud_name = settings.CLOUDINARY_CLOUD_NAME.strip()
    api_key = settings.CLOUDINARY_API_KEY.strip()
    api_secret = settings.CLOUDINARY_API_SECRET.strip()
    if not cloud_name or not api_key or not api_secret:
        raise ConfigurationError(
            "Cloudinary storage is not configured. Please set CLOUDINARY_CLOUD_NAME, "
            "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
        )
    return cloud_name, api_key, api_secret


def upload_image_asset(
    image: ValidatedImage,
    user_id: str,
    settings: Settings,
    folder_key: str = "complaint_original",
    delivery_type: str = "upload",
    http_post=requests.post,
) -> CloudinaryUploadResult:
    """
    Upload validated, EXIF-cleaned image bytes to Cloudinary with signed SHA-1 params
    and deterministic public_id deduplication.
    """
    cloud_name, api_key, api_secret = _require_cloudinary_creds(settings)
    folder = CLOUDINARY_FOLDERS.get(folder_key, CLOUDINARY_FOLDERS["complaint_original"])
    safe_hash = hashlib.sha256(image.sha256.encode("utf-8")).hexdigest()[:32]
    safe_user = "".join(ch for ch in str(user_id) if ch.isalnum())[:40] or "user"
    public_id = f"{folder}/{safe_user}/{safe_hash}"

    upload_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
    last_error: Optional[Exception] = None

    for attempt in range(1, 3):
        timestamp = int(time.time())
        sign_params: Dict[str, Any] = {
            "public_id": public_id,
            "timestamp": timestamp,
        }
        if delivery_type and delivery_type != "upload":
            sign_params["type"] = delivery_type
        signature = _sign_cloudinary_params(sign_params, api_secret)

        post_data: Dict[str, Any] = {
            "api_key": api_key,
            "timestamp": timestamp,
            "public_id": public_id,
            "signature": signature,
        }
        if delivery_type and delivery_type != "upload":
            post_data["type"] = delivery_type

        try:
            response = http_post(
                upload_url,
                data=post_data,
                files={
                    "file": (
                        f"complaint.{image.extension}",
                        image.content,
                        image.mime_type,
                    )
                },
                timeout=settings.HTTP_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            last_error = exc
            logger.warning("Cloudinary upload attempt %d network error: %s", attempt, type(exc).__name__)
            if attempt < 2:
                time.sleep(1)
                continue
            raise ExternalServiceError("Failed to upload photo evidence to storage.") from exc

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.ok:
            secure_url = data.get("secure_url")
            if secure_url:
                return CloudinaryUploadResult(
                    provider="cloudinary",
                    asset_id=data.get("asset_id"),
                    public_id=str(data.get("public_id") or public_id),
                    secure_url=str(secure_url),
                    format=str(data.get("format") or image.extension),
                    width=int(data.get("width") or image.width),
                    height=int(data.get("height") or image.height),
                    size_bytes=int(data.get("bytes") or len(image.content)),
                    access_type="restricted" if delivery_type == "authenticated" else "public_https",
                )
            raise ExternalServiceError("Evidence upload succeeded but returned no HTTPS URL.")

        if response.status_code >= 500 and attempt < 2:
            last_error = RuntimeError(f"HTTP {response.status_code}")
            time.sleep(1)
            continue

        msg = (data.get("error") or {}).get("message") or f"HTTP {response.status_code}"
        raise ExternalServiceError(f"Evidence image upload failed: {msg}")

    raise ExternalServiceError(f"Evidence image upload failed: {last_error}")


def upload_complaint_image(
    image: ValidatedImage,
    user_id: str,
    settings: Settings,
    http_post=requests.post,
    delivery_type: str = "upload",
) -> str:
    """Backward-compatible wrapper returning the Cloudinary HTTPS secure_url."""
    result = upload_image_asset(
        image=image,
        user_id=user_id,
        settings=settings,
        folder_key="complaint_original",
        delivery_type=delivery_type,
        http_post=http_post,
    )
    return result.secure_url


def delete_cloudinary_asset(
    public_id: str,
    settings: Settings,
    delivery_type: str = "upload",
    http_post=requests.post,
) -> bool:
    """Delete an abandoned or temporary Cloudinary image asset via signed destroy endpoint."""
    cloud_name, api_key, api_secret = _require_cloudinary_creds(settings)
    cleaned_id = str(public_id or "").strip()
    if not cleaned_id:
        return False

    destroy_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/destroy"
    timestamp = int(time.time())
    sign_params: Dict[str, Any] = {"public_id": cleaned_id, "timestamp": timestamp}
    if delivery_type and delivery_type != "upload":
        sign_params["type"] = delivery_type
    signature = _sign_cloudinary_params(sign_params, api_secret)

    payload: Dict[str, Any] = {
        "api_key": api_key,
        "public_id": cleaned_id,
        "timestamp": timestamp,
        "signature": signature,
    }
    if delivery_type and delivery_type != "upload":
        payload["type"] = delivery_type

    try:
        resp = http_post(destroy_url, data=payload, timeout=settings.HTTP_TIMEOUT_SECONDS)
        if not resp.ok:
            return False
        body = resp.json() if hasattr(resp, "json") else {}
        return str(body.get("result") or "").lower() in {"ok", "not found"}
    except Exception as exc:
        logger.warning("Cloudinary asset cleanup failed (%s)", type(exc).__name__)
        return False


def purge_stale_staging_files(staging_dir: Path, max_age_seconds: int = 86400) -> int:
    """Remove expired local staging photos older than max_age_seconds from backend/.staging."""
    if not staging_dir.exists() or not staging_dir.is_dir():
        return 0
    cutoff = time.time() - max(max_age_seconds, 0)
    removed = 0
    for item in staging_dir.iterdir():
        if not item.is_file():
            continue
        try:
            if item.stat().st_mtime < cutoff:
                item.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed
