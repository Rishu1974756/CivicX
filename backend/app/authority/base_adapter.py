from abc import ABC, abstractmethod
import json
from pathlib import Path
from typing import Any, Dict, Optional

from app.authority.schemas import (
    AuthorityMetadata,
    CategoryMapping,
    IntegrationMethod,
    StatusSyncOutcome,
    SubmissionContext,
    SubmissionOutcome,
)
from app.core.config import Settings
from app.database.models import ComplaintStatus


def _normalize_place(value: Optional[str]) -> str:
    return " ".join(str(value or "").strip().lower().split())


class AuthorityAdapter(ABC):
    """Contract that every authority integration plugin must implement."""

    @property
    @abstractmethod
    def metadata(self) -> AuthorityMetadata:
        """Static verified authority capabilities, coverage, and category mappings."""

    def is_configured(self, settings: Settings) -> bool:
        """Whether required credentials for automated API submission are present."""
        if self.metadata.submission_method in {
            IntegrationMethod.OFFICIAL_PORTAL_HANDOFF,
            IntegrationMethod.MANUAL_SUBMISSION_ASSISTANCE,
        }:
            return True
        for env_name in self.metadata.auth_requirements.env_vars:
            if not str(getattr(settings, env_name, "") or "").strip():
                return False
        return True

    def supports_location(self, state: Optional[str], city: Optional[str]) -> bool:
        """Check whether this authority covers the resolved state and city."""
        states = [_normalize_place(s) for s in self.metadata.states]
        cities = [_normalize_place(c) for c in self.metadata.cities]

        state_ok = "all" in states or (_normalize_place(state) in states)
        city_ok = "all" in cities or (_normalize_place(city) in cities)
        return state_ok and city_ok

    def map_issue(self, issue_type: str, sector: str) -> Optional[CategoryMapping]:
        """Map canonical issue_type or sector to this authority's official category."""
        if sector not in self.metadata.supported_sectors:
            return None
        if issue_type in self.metadata.category_mappings:
            return self.metadata.category_mappings[issue_type]
        return self.metadata.sector_fallbacks.get(sector)

    def get_supported_categories(self) -> list[Dict[str, str]]:
        """Standardized category list exposed across REST API and MCP integrations."""
        items: Dict[str, Dict[str, str]] = {}
        for issue_type, cat in self.metadata.category_mappings.items():
            items[cat.category_id] = {
                "issue_type": issue_type,
                "category_id": cat.category_id,
                "category_name": cat.category_name,
                "sector": cat.sector,
            }
        return list(items.values())

    def get_required_fields(self, category: Optional[str] = None) -> list[str]:
        """Return required citizen and evidence fields documented for this authority."""
        return list(self.metadata.required_fields)

    def validate_complaint(self, context: SubmissionContext) -> Dict[str, Any]:
        """Validate required fields, GPS availability, and evidence photo constraints."""
        errors: list[str] = []
        if not context.formal_description.strip():
            errors.append("Formal complaint description is required.")
        if self.metadata.gps_requirements.required and (
            context.location.latitude == 0.0 and context.location.longitude == 0.0
        ):
            errors.append("Verified GPS coordinates are required.")
        if self.metadata.image_requirements.requires_public_url and not context.image_url:
            errors.append("Public HTTPS image URL is required.")
        return {"valid": len(errors) == 0, "errors": errors}

    def prepare_payload_preview(self, context: SubmissionContext) -> Dict[str, Any]:
        """Return non-secret structured fields prepared for this authority."""
        return {
            "authority": self.metadata.authority_name,
            "category_id": context.category_id,
            "category_name": context.category_name,
            "sector": context.sector,
            "location": context.location.formatted_address,
            "coordinates": {
                "latitude": context.location.latitude,
                "longitude": context.location.longitude,
            },
            "landmark": context.landmark,
            "description": context.formal_description,
            "public_safety_impact": context.public_safety_impact,
            "action_required": context.action_required,
        }

    @abstractmethod
    def submit_complaint(self, context: SubmissionContext, settings: Settings) -> SubmissionOutcome:
        """Execute official API submission or build verified portal-handoff package."""

    @abstractmethod
    def fetch_status(
        self,
        government_id: str,
        user: Dict[str, Any],
        settings: Settings,
    ) -> StatusSyncOutcome:
        """Query official status if supported; never fabricate status."""


class ConfigDrivenPortalHandoffAdapter(AuthorityAdapter):
    """
    Reusable adapter driven purely by JSON configuration for official government portals
    that do not offer a public automated API (portal handoff / manual assistance).
    """

    def __init__(self, config_path: Path) -> None:
        with open(config_path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        self._metadata = AuthorityMetadata.model_validate(raw)

    @property
    def metadata(self) -> AuthorityMetadata:
        return self._metadata

    def submit_complaint(self, context: SubmissionContext, settings: Settings) -> SubmissionOutcome:
        meta = self.metadata
        handoff_payload = self.prepare_payload_preview(context)
        if context.image_url:
            handoff_payload["evidence_image_url"] = context.image_url

        instructions = (
            f"{meta.authority_name} does not expose a public automated submission API. "
            f"Your complaint has been verified and formatted for submission on the official portal "
            f"({meta.official_portal_url}). Open the portal, log in with your citizen credentials, "
            f"paste the prepared summary and GPS coordinates, and attach your evidence photo."
        )

        return SubmissionOutcome(
            success=True,
            status=ComplaintStatus.AWAITING_CITIZEN_ACTION,
            government_id=None,
            government_status="Awaiting manual portal submission by citizen",
            submission_method=meta.submission_method,
            portal_url=meta.official_portal_url,
            handoff_payload=handoff_payload,
            handoff_instructions=instructions,
            message=f"Prepared official portal handoff package for {meta.authority_name}.",
            raw_summary={"mode": meta.submission_method.value, "portal_url": meta.official_portal_url},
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
            message=(
                f"{self.metadata.authority_name} does not provide automated status sync via API. "
                f"Check status directly at {self.metadata.official_portal_url}."
            ),
        )
