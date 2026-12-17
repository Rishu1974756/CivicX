from email.message import EmailMessage
import logging
import smtplib
from typing import Any, Callable, Dict, Optional

from app.authority.base_adapter import AuthorityAdapter
from app.authority.schemas import (
    AuthorityMetadata,
    IntegrationMethod,
    StatusSyncOutcome,
    SubmissionContext,
    SubmissionOutcome,
)
from app.core.config import Settings
from app.database.models import ComplaintStatus


logger = logging.getLogger(__name__)


class VerifiedEmailAdapter(AuthorityAdapter):
    """
    Sends confirmed grievance packets strictly to explicitly verified, allowlisted
    municipal grievance email addresses. Email delivery never impersonates an official
    government portal registration.
    """

    def __init__(
        self,
        metadata: AuthorityMetadata,
        verified_recipient_email: str,
        smtp_client_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        cleaned_email = str(verified_recipient_email or "").strip().lower()
        if "@" not in cleaned_email:
            raise ValueError("Verified official recipient email address is required.")
        self._metadata = metadata
        self._verified_recipient_email = cleaned_email
        self._smtp_factory = smtp_client_factory or smtplib.SMTP

    @property
    def metadata(self) -> AuthorityMetadata:
        return self._metadata

    @property
    def access_status(self) -> str:
        return "email_accepted"

    def is_configured(self, settings: Settings) -> bool:
        return bool(
            getattr(settings, "EMAIL_DISPATCH_ENABLED", False)
            and getattr(settings, "has_smtp_config", False)
            and self._verified_recipient_email
        )

    def build_email_message(self, context: SubmissionContext, settings: Settings) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = f"[CivicX Grievance {context.internal_complaint_id}] {context.category_name} — {context.location.city or context.location.state or 'Location'}"
        msg["From"] = settings.SMTP_FROM_EMAIL.strip()
        msg["To"] = self._verified_recipient_email
        msg["Reply-To"] = context.email
        body_lines = [
            f"Reference ID: {context.internal_complaint_id}",
            f"Authority: {self.metadata.authority_name}",
            f"Category: {context.category_name} ({context.category_id})",
            f"Sector: {context.sector}",
            f"Location: {context.location.formatted_address}",
            f"GPS Coordinates: {context.location.latitude}, {context.location.longitude}",
            f"Landmark: {context.landmark}",
            "",
            "Description:",
            context.formal_description,
            "",
            "Public Safety Impact:",
            context.public_safety_impact,
            "",
            "Requested Action:",
            context.action_required,
            "",
            f"Evidence Photo URL: {context.image_url or 'Attached / Pending'}",
            f"Reported By: {context.full_name} ({context.mobile_number}, {context.email})",
        ]
        msg.set_content("\n".join(body_lines))
        return msg

    def submit_complaint(self, context: SubmissionContext, settings: Settings) -> SubmissionOutcome:
        if not self.is_configured(settings):
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_EMAIL,
                portal_url=self.metadata.official_portal_url,
                message="Official email delivery is disabled or SMTP credentials are not configured.",
                raw_summary={"error": "SMTP_NOT_CONFIGURED"},
            )

        msg = self.build_email_message(context, settings)
        try:
            with self._smtp_factory(settings.SMTP_HOST.strip(), settings.SMTP_PORT, timeout=min(settings.HTTP_TIMEOUT_SECONDS, 15.0)) as server:
                if getattr(settings, "SMTP_USE_TLS", True) and hasattr(server, "starttls"):
                    server.starttls()
                if settings.SMTP_USERNAME.strip() and settings.SMTP_PASSWORD.strip():
                    server.login(settings.SMTP_USERNAME.strip(), settings.SMTP_PASSWORD.strip())
                server.send_message(msg)
        except Exception as exc:
            logger.warning("Verified grievance email delivery failed: %s", type(exc).__name__)
            return SubmissionOutcome(
                success=False,
                status=ComplaintStatus.SUBMISSION_FAILED,
                submission_method=IntegrationMethod.OFFICIAL_EMAIL,
                portal_url=self.metadata.official_portal_url,
                message=f"Could not deliver grievance email ({type(exc).__name__}).",
                raw_summary={"error": type(exc).__name__},
            )

        return SubmissionOutcome(
            success=True,
            status=ComplaintStatus.AWAITING_CITIZEN_ACTION,
            government_id=None,
            government_status="Email dispatched to verified municipal address (not yet officially registered)",
            submission_method=IntegrationMethod.OFFICIAL_EMAIL,
            portal_url=self.metadata.official_portal_url,
            handoff_instructions=(
                f"Formatted complaint emailed to {self._verified_recipient_email}. "
                "Email dispatch does not guarantee an automated government ticket ID until acknowledged by the authority."
            ),
            message=f"Official grievance email sent to {self._verified_recipient_email}.",
            internal_status_override="email_sent",
            raw_summary={"recipient": self._verified_recipient_email, "email_dispatched": True},
        )

    def fetch_status(
        self,
        government_id: str,
        user: Dict[str, Any],
        settings: Settings,
    ) -> StatusSyncOutcome:
        return StatusSyncOutcome(
            supported=False,
            status=ComplaintStatus.GOV_STATUS_UNAVAILABLE,
            government_status=None,
            message="Email-based grievance channels do not provide automated status synchronization.",
        )
