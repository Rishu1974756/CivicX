import json
import logging
from pathlib import Path
import re
import time
from typing import Any, Dict, Optional

import requests

from app.authority.base_adapter import AuthorityAdapter
from app.authority.schemas import (
    AuthorityMetadata,
    IntegrationMethod,
    StatusSyncOutcome,
    SubmissionContext,
    SubmissionOutcome,
)
from app.core.config import Settings
from app.core.exceptions import redact_secrets
from app.database.models import ComplaintStatus


logger = logging.getLogger(__name__)

_CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

_SWACHHATA_STATUS_MAP = {
    1: (ComplaintStatus.SUBMITTED, "Open on Swachhata", "pending"),
    3: (ComplaintStatus.GOV_ASSIGNED, "Assigned to Engineer", "assigned"),
    4: (ComplaintStatus.GOV_RESOLVED, "Resolved on Swachhata", "resolved"),
    6: (ComplaintStatus.GOV_REJECTED, "Rejected on Swachhata", "rejected"),
}


def normalize_indian_mobile(value: str) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) > 10:
        digits = digits[-10:]
    return digits


class SwachhataAdapter(AuthorityAdapter):
    """Official Swachhata MoHUA API adapter based on Integrate_With_Swachhata_App_V2.2.pdf."""

    def __init__(self, http_client=None) -> None:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        self._metadata = AuthorityMetadata.model_validate(raw)
        self._http = http_client or requests

    @property
    def metadata(self) -> AuthorityMetadata:
        return self._metadata

    def build_post_complaint_params(self, context: SubmissionContext, settings: Settings) -> Dict[str, Any]:
        """Format official Swachhata /sbm/v1/post-complaint query parameters."""
        mobile = normalize_indian_mobile(context.mobile_number)
        if len(mobile) != 10:
            raise ValueError("A valid 10-digit mobile number is required for Swachhata submission.")
        if not context.image_url:
            raise ValueError("Public HTTPS image URL is required for Swachhata submission.")

        landmark_text = f"{context.landmark} — {context.formal_description}".strip()
        if len(landmark_text) > 500:
            landmark_text = landmark_text[:497] + "..."

        return {
            "vendor_name": settings.SWACHHATA_VENDOR_NAME.strip(),
            "access_key": settings.SWACHHATA_ACCESS_KEY.strip(),
            "mobileNumber": mobile,
            "categoryId": int(context.category_id),
            "complaintLatitude": float(context.location.latitude),
            "complaintLongitude": float(context.location.longitude),
            "complaintLocation": str(context.location.formatted_address),
            "complaintLandmark": landmark_text or "Public area",
            "fullName": str(context.full_name),
            "userLatitude": float(context.location.latitude),
            "userLongitude": float(context.location.longitude),
            "userLocation": str(context.location.formatted_address),
            "macAddress": "",
            "deviceToken": "",
            "deviceOs": "external",
            "file": str(context.image_url),
        }

    def submit_complaint(self, context: SubmissionContext, settings: Settings) -> SubmissionOutcome:
        if not self.is_configured(settings):
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message=(
                    "Swachhata API submission could not run because SWACHHATA_VENDOR_NAME "
                    "or SWACHHATA_ACCESS_KEY is not configured."
                ),
                raw_summary={"error": "MISSING_SWACHHATA_CREDENTIALS"},
            )

        try:
            params = self.build_post_complaint_params(context, settings)
        except ValueError as exc:
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message=str(exc),
                raw_summary={"error": "INVALID_SUBMISSION_INPUT"},
            )

        endpoint = f"{settings.SWACHHATA_API_BASE_URL.rstrip('/')}/sbm/v1/post-complaint"
        last_error: Optional[str] = None

        for attempt in range(1, 3):
            try:
                response = self._http.post(
                    endpoint,
                    params=params,
                    headers={"Accept": "application/json"},
                    timeout=settings.HTTP_TIMEOUT_SECONDS,
                )
            except requests.RequestException as exc:
                last_error = redact_secrets(f"Network error contacting Swachhata: {type(exc).__name__}")
                logger.warning("Swachhata post-complaint attempt %d failed: %s", attempt, type(exc).__name__)
                if attempt < 2:
                    time.sleep(1)
                    continue
                return SubmissionOutcome(
                    success=False,
                    status=ComplaintStatus.SUBMISSION_FAILED,
                    submission_method=IntegrationMethod.OFFICIAL_API,
                    portal_url=self.metadata.official_portal_url,
                    message=last_error,
                    ambiguous_outcome=True,
                    internal_status_override="submission_unknown",
                    raw_summary={
                        "error": last_error,
                        "ambiguous_outcome": True,
                        "timeout": isinstance(exc, requests.Timeout),
                    },
                )

            try:
                data = response.json()
            except ValueError:
                data = {}

            complaint_obj = data.get("complaint") or {}
            government_id = (
                complaint_obj.get("generic_id")
                or data.get("generic_id")
                or data.get("complaint_id")
            )

            if response.ok and government_id:
                return SubmissionOutcome(
                    success=True,
                    status=ComplaintStatus.SUBMITTED,
                    government_id=str(government_id),
                    government_status="Open on Swachhata",
                    submission_method=IntegrationMethod.OFFICIAL_API,
                    portal_url=self.metadata.official_portal_url,
                    message="Complaint submitted to Swachhata successfully.",
                    raw_summary={
                        "httpCode": data.get("httpCode", response.status_code),
                        "code": data.get("code"),
                        "message": data.get("message"),
                        "generic_id": str(government_id),
                    },
                )

            if response.status_code >= 500 and attempt < 2:
                last_error = f"HTTP {response.status_code}"
                time.sleep(1)
                continue

            error_msg = (
                data.get("message")
                or data.get("error")
                or f"HTTP {response.status_code}"
            )
            safe_error = redact_secrets(str(error_msg)[:300])
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message=f"Swachhata API rejected submission ({response.status_code}): {safe_error}",
                raw_summary={"http_status": response.status_code, "error": safe_error},
            )

        return SubmissionOutcome(
            success=False,
            status=ComplaintStatus.SUBMISSION_FAILED,
            submission_method=IntegrationMethod.OFFICIAL_API,
            portal_url=self.metadata.official_portal_url,
            message=last_error or "Swachhata submission failed.",
            raw_summary={"error": last_error or "UNKNOWN"},
        )

    def fetch_status(
        self,
        government_id: str,
        user: Dict[str, Any],
        settings: Settings,
    ) -> StatusSyncOutcome:
        """
        Query /sbm/v1/getComplaints documented on pages 7-9 of Integrate_With_Swachhata_App_V2.2.pdf.
        Only reports status returned legitimately by Swachhata.
        """
        if not government_id:
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="No Government Complaint ID was issued for this record.",
            )

        if not self.is_configured(settings):
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="Swachhata credentials are not configured; cannot sync live status.",
            )

        endpoint = f"{settings.SWACHHATA_API_BASE_URL.rstrip('/')}/sbm/v1/getComplaints"
        base_params = {
            "vendor_name": settings.SWACHHATA_VENDOR_NAME.strip(),
            "access_key": settings.SWACHHATA_ACCESS_KEY.strip(),
            "page": 1,
        }

        numeric_id: Optional[str] = None
        if "C" in government_id:
            suffix = government_id.split("C")[-1]
            if suffix.isdigit():
                numeric_id = suffix

        # Check documented Swachhata statuses: 1 (Open), 3 (Assigned), 4 (Resolved), 6 (Rejected)
        for status_code in (4, 3, 6, 1):
            params = {**base_params, "status": status_code}
            try:
                response = self._http.get(
                    endpoint,
                    params=params,
                    headers={"Accept": "application/json"},
                    timeout=min(settings.HTTP_TIMEOUT_SECONDS, 15.0),
                )
                if not response.ok:
                    continue
                data = response.json()
            except (requests.RequestException, ValueError) as exc:
                logger.warning("Swachhata status sync failed: %s", type(exc).__name__)
                return StatusSyncOutcome(
                    supported=True,
                    status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                    message="Unable to reach Swachhata status service right now.",
                )

            for item in data.get("complaints") or []:
                item_generic = str(item.get("complaintGenericId") or "")
                item_numeric = str(item.get("complaintId") or "")
                if item_generic == government_id or (numeric_id and item_numeric == numeric_id):
                    mapped_status, gov_label, norm_official = _SWACHHATA_STATUS_MAP.get(
                        int(item.get("status", status_code)),
                        (ComplaintStatus.GOV_STATUS_UNAVAILABLE, "Unknown Swachhata status", "pending"),
                    )
                    return StatusSyncOutcome(
                        supported=True,
                        status=mapped_status,
                        government_status=gov_label,
                        official_status_raw=str(item.get("status", status_code)),
                        official_status_normalized=norm_official,
                        message=f"Synced live status from Swachhata: {gov_label}.",
                        details={
                            "wardName": item.get("wardName"),
                            "ulb": item.get("ulb"),
                            "city": item.get("city"),
                            "swachhata_status_code": item.get("status"),
                        },
                    )

        return StatusSyncOutcome(
            supported=True,
            status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
            message="Complaint ID was not found in recent vendor records from Swachhata.",
        )
