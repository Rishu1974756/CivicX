import json
import logging
from pathlib import Path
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

_DIGIT_STATUS_MAP = {
    "PENDINGFORASSIGNMENT": (ComplaintStatus.SUBMITTED, "Pending Assignment in DIGIT PGR", "pending"),
    "PENDINGATLME": (ComplaintStatus.GOV_ASSIGNED, "Assigned to Last Mile Employee (DIGIT PGR)", "assigned"),
    "PENDINGATSUPERVISOR": (ComplaintStatus.GOV_ASSIGNED, "Pending Supervisor Review (DIGIT PGR)", "in_progress"),
    "RESOLVED": (ComplaintStatus.GOV_RESOLVED, "Resolved in DIGIT PGR", "resolved"),
    "CLOSEDAFTERRESOLUTION": (ComplaintStatus.GOV_RESOLVED, "Closed After Resolution (DIGIT PGR)", "closed"),
    "REJECTED": (ComplaintStatus.GOV_REJECTED, "Rejected in DIGIT PGR", "rejected"),
}


class DigitPgrAdapter(AuthorityAdapter):
    """
    Adapter implementing eGov DIGIT PGR v2 OpenAPI specification:
    - POST /pgr-services/v2/request/_create
    - POST /pgr-services/v2/request/_search
    Remains inactive unless DIGIT_PGR_ENABLED=True and authorized tenant/token credentials exist.
    """

    requires_enable_flag = True

    def __init__(self, http_client=None) -> None:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        self._metadata = AuthorityMetadata.model_validate(raw)
        self._http = http_client or requests

    @property
    def metadata(self) -> AuthorityMetadata:
        return self._metadata

    @property
    def access_status(self) -> str:
        return "documented_awaiting_authorization"

    def is_configured(self, settings: Settings) -> bool:
        return bool(getattr(settings, "DIGIT_PGR_ENABLED", False) and getattr(settings, "has_digit_pgr_config", False))

    def build_create_payload(self, context: SubmissionContext, settings: Settings) -> Dict[str, Any]:
        tenant_id = settings.DIGIT_PGR_TENANT_ID.strip()
        mobile = "".join(ch for ch in str(context.mobile_number or "") if ch.isdigit())[-10:]
        if len(mobile) != 10:
            raise ValueError("A valid 10-digit citizen mobile number is required for DIGIT PGR submission.")
        return {
            "RequestInfo": {
                "apiId": "Rainmaker",
                "ver": "1.0",
                "action": "_create",
                "authToken": settings.DIGIT_PGR_AUTH_TOKEN.strip(),
            },
            "service": {
                "tenantId": tenant_id,
                "serviceCode": context.category_id,
                "description": context.formal_description[:500],
                "source": "web",
                "additionalDetail": {
                    "civicxReference": context.internal_complaint_id,
                    "actionRequired": context.action_required,
                },
                "address": {
                    "city": context.location.city or "",
                    "district": context.location.district or "",
                    "state": context.location.state or "",
                    "pincode": context.location.postcode or "",
                    "landmark": context.landmark,
                    "locality": {"code": context.location.suburb or context.location.neighbourhood or "SUN01"},
                    "geoLocation": {
                        "latitude": float(context.location.latitude),
                        "longitude": float(context.location.longitude),
                    },
                },
                "citizen": {
                    "name": context.full_name,
                    "mobileNumber": mobile,
                    "type": "CITIZEN",
                },
            },
            "workflow": {
                "action": "APPLY",
                "comments": f"Submitted via CivicX ({context.internal_complaint_id})",
            },
        }

    def submit_complaint(self, context: SubmissionContext, settings: Settings) -> SubmissionOutcome:
        if not self.is_configured(settings):
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message="DIGIT PGR integration is awaiting deployment authorization or sandbox configuration.",
                raw_summary={"error": "DIGIT_PGR_NOT_AUTHORIZED"},
            )

        try:
            payload = self.build_create_payload(context, settings)
        except ValueError as exc:
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message=str(exc),
                raw_summary={"error": "INVALID_DIGIT_INPUT"},
            )

        endpoint = f"{settings.DIGIT_PGR_BASE_URL.rstrip('/')}/pgr-services/v2/request/_create"
        try:
            resp = self._http.post(
                endpoint,
                json=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=settings.HTTP_TIMEOUT_SECONDS,
            )
        except requests.Timeout as exc:
            # Ambiguous timeout: never auto-retry _create without verifying first
            safe_err = redact_secrets(f"DIGIT PGR request timed out: {type(exc).__name__}")
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message="DIGIT PGR request timed out; submission outcome is unconfirmed until checked.",
                ambiguous_outcome=True,
                internal_status_override="submission_unknown",
                raw_summary={"error": safe_err, "ambiguous_outcome": True, "timeout": True},
            )
        except requests.RequestException as exc:
            safe_err = redact_secrets(f"DIGIT PGR network error: {type(exc).__name__}")
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message=safe_err,
                raw_summary={"error": safe_err},
            )

        try:
            data = resp.json()
        except ValueError:
            data = {}

        wrappers = data.get("ServiceWrappers") or []
        first_service = (wrappers[0].get("service") if wrappers else None) or {}
        service_request_id = first_service.get("serviceRequestId")

        if resp.ok and service_request_id:
            return SubmissionOutcome(
                success=True,
                status=ComplaintStatus.SUBMITTED,
                government_id=str(service_request_id),
                government_status="Pending Assignment in DIGIT PGR",
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url=self.metadata.official_portal_url,
                message="Complaint created in DIGIT PGR successfully.",
                raw_summary={"serviceRequestId": str(service_request_id), "tenantId": settings.DIGIT_PGR_TENANT_ID},
            )

        safe_error = redact_secrets(str(data.get("Errors") or f"HTTP {resp.status_code}")[:300])
        return SubmissionOutcome(
            success=False,
            status=ComplaintStatus.SUBMISSION_FAILED,
            submission_method=IntegrationMethod.OFFICIAL_API,
            portal_url=self.metadata.official_portal_url,
            message=f"DIGIT PGR rejected submission ({resp.status_code}): {safe_error}",
            raw_summary={"http_status": resp.status_code, "error": safe_error},
        )

    def fetch_status(
        self,
        government_id: str,
        user: Dict[str, Any],
        settings: Settings,
    ) -> StatusSyncOutcome:
        if not government_id:
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="No DIGIT PGR serviceRequestId was issued for this record.",
            )
        if not self.is_configured(settings):
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="DIGIT PGR credentials are not configured; cannot query status.",
            )

        endpoint = f"{settings.DIGIT_PGR_BASE_URL.rstrip('/')}/pgr-services/v2/request/_search"
        params = {
            "tenantId": settings.DIGIT_PGR_TENANT_ID.strip(),
            "serviceRequestId": government_id,
        }
        payload = {
            "RequestInfo": {
                "apiId": "Rainmaker",
                "ver": "1.0",
                "action": "_search",
                "authToken": settings.DIGIT_PGR_AUTH_TOKEN.strip(),
            }
        }
        try:
            resp = self._http.post(
                endpoint,
                params=params,
                json=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=min(settings.HTTP_TIMEOUT_SECONDS, 15.0),
            )
            data = resp.json() if resp.ok else {}
        except (requests.RequestException, ValueError) as exc:
            logger.warning("DIGIT PGR status search error: %s", type(exc).__name__)
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="Unable to contact DIGIT PGR search endpoint right now.",
            )

        wrappers = data.get("ServiceWrappers") or []
        if not wrappers:
            return StatusSyncOutcome(
                supported=True,
                status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
                message="No matching DIGIT PGR service request found.",
            )

        service = wrappers[0].get("service") or {}
        raw_status = str(service.get("applicationStatus") or "").upper()
        mapped_status, gov_label, norm_status = _DIGIT_STATUS_MAP.get(
            raw_status,
            (ComplaintStatus.GOV_STATUS_UNAVAILABLE, raw_status or "Unknown DIGIT status", "pending"),
        )
        return StatusSyncOutcome(
            supported=True,
            status=mapped_status,
            government_status=gov_label,
            official_status_raw=raw_status or None,
            official_status_normalized=norm_status,
            message=f"Synced status from DIGIT PGR: {gov_label}.",
            details={"serviceRequestId": service.get("serviceRequestId"), "tenantId": service.get("tenantId")},
        )
