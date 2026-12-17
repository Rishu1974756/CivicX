from typing import List, Optional

from app.authority.base_adapter import _normalize_place
from app.authority.registry import AuthorityRegistry
from app.authority.schemas import (
    AuthorityResolutionResult,
    ClarificationOption,
    IntegrationMethod,
    ResolvedAuthorityCandidate,
)
from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.database.models import LocationInfo
from app.database.seeds.india_geo import resolve_state_record


_METHOD_SCORES = {
    IntegrationMethod.OFFICIAL_API: 40,
    IntegrationMethod.AUTHORIZED_PARTNER: 35,
    IntegrationMethod.OFFICIAL_PORTAL_HANDOFF: 20,
    IntegrationMethod.OFFICIAL_EMAIL: 15,
    IntegrationMethod.MANUAL_SUBMISSION_ASSISTANCE: 10,
}


class AuthorityResolver:
    """
    Deterministic resolver matching verified issue + sector + location
    against the registered authority catalog. Never uses LLM guessing.
    """

    def __init__(self, registry: AuthorityRegistry) -> None:
        self._registry = registry

    def _classify_jurisdiction(self, location: LocationInfo, road_ownership: Optional[str]) -> str:
        if road_ownership == "national_highway":
            return "highway"
        road_lower = str(location.road or "").lower()
        addr_lower = str(location.formatted_address or "").lower()
        if any(tok in road_lower or tok in addr_lower for tok in ("nh-", "nh ", "national highway", "expressway")):
            return "highway"
        if location.city or location.suburb:
            return "urban"
        return "rural"

    def resolve(
        self,
        issue_type: str,
        sector: str,
        location: LocationInfo,
        settings: Settings,
        preferred_authority_id: Optional[str] = None,
        road_ownership: Optional[str] = None,
        jurisdiction_type: Optional[str] = None,
    ) -> AuthorityResolutionResult:
        candidates: List[ResolvedAuthorityCandidate] = []
        state_rec = resolve_state_record(location.state)
        canonical_state = state_rec["name"] if state_rec else location.state
        norm_state = _normalize_place(canonical_state)
        norm_city = _normalize_place(location.city)
        effective_jurisdiction = jurisdiction_type or self._classify_jurisdiction(location, road_ownership)

        for adapter in self._registry.list_adapters():
            meta = adapter.metadata
            if not adapter.supports_location(canonical_state, location.city):
                continue

            mapping = adapter.map_issue(issue_type, sector)
            if mapping is None:
                continue

            configured = adapter.is_configured(settings)
            if getattr(adapter, "requires_enable_flag", False) and not configured:
                continue

            # Geographic specificity score
            cities_norm = [_normalize_place(c) for c in meta.cities]
            states_norm = [_normalize_place(s) for s in meta.states]
            if norm_city and norm_city in cities_norm:
                geo_score = 50
                geo_reason = f"Exact city match ({location.city})"
            elif norm_state and norm_state in states_norm:
                geo_score = 35
                geo_reason = f"State coverage ({location.state})"
            else:
                geo_score = 15
                geo_reason = "National coverage"

            method_score = _METHOD_SCORES[meta.submission_method]
            config_bonus = 15 if configured else 0
            exact_issue_bonus = 10 if issue_type in meta.category_mappings else 0
            total_score = geo_score + method_score + config_bonus + exact_issue_bonus + (meta.priority // 10)

            # Road ownership routing adjustment (never guess National Highway vs Municipal street silently)
            if sector == "roads" and (road_ownership == "national_highway" or effective_jurisdiction == "highway") and meta.authority_id == "nhai_highways":
                total_score += 120
            elif sector == "roads" and road_ownership == "municipal" and meta.level in {"municipal", "state"}:
                total_score += 40

            if preferred_authority_id and meta.authority_id == preferred_authority_id:
                total_score += 200

            reason = (
                f"{geo_reason}; {meta.submission_method.value}"
                f"{' (API credentials configured)' if configured and meta.submission_method == IntegrationMethod.OFFICIAL_API else ''}; "
                f"mapped to '{mapping.category_name}'"
            )

            candidates.append(
                ResolvedAuthorityCandidate(
                    authority_id=meta.authority_id,
                    authority_name=meta.authority_name,
                    level=meta.level,
                    submission_method=meta.submission_method,
                    supports_status_retrieval=meta.supports_status_retrieval,
                    configured=configured,
                    category_id=mapping.category_id,
                    category_name=mapping.category_name,
                    sector=mapping.sector,
                    official_portal_url=meta.official_portal_url,
                    official_documentation_ref=meta.official_documentation_ref,
                    required_fields=meta.required_fields,
                    image_requirements=meta.image_requirements,
                    gps_requirements=meta.gps_requirements,
                    auth_requirements=meta.auth_requirements,
                    score=total_score,
                    match_reason=reason,
                )
            )

        if not candidates:
            raise NotFoundError(
                f"No registered authority supports sector '{sector}' in "
                f"{location.city or 'your city'}, {location.state or 'your state'}."
            )

        candidates.sort(key=lambda c: (-c.score, c.authority_name))

        is_ambiguous = False
        ambiguity_reason: Optional[str] = None
        clarifications: List[ClarificationOption] = []

        if sector == "roads" and not road_ownership and not preferred_authority_id and len(candidates) > 1:
            is_ambiguous = True
            ambiguity_reason = (
                "Road damage routing depends on road ownership (Municipal street, State PWD road, or National Highway). "
                "Review the verified authority options below or specify the road type."
            )
            clarifications.append(
                ClarificationOption(
                    field="road_ownership",
                    label="Who manages this road?",
                    options=[
                        {"value": "municipal", "label": "City / Municipal Street"},
                        {"value": "state_pwd", "label": "State Highway / PWD Road"},
                        {"value": "national_highway", "label": "National Highway (NHAI)"},
                    ],
                )
            )
        elif not preferred_authority_id and len(candidates) > 1 and (candidates[0].score - candidates[1].score) <= 10:
            is_ambiguous = True
            ambiguity_reason = (
                f"Multiple verified authorities may handle this {sector.replace('_', ' ')} issue. "
                "Confirm the most appropriate authority below before submission."
            )

        return AuthorityResolutionResult(
            primary=candidates[0],
            eligible_authorities=candidates,
            jurisdiction_classification=effective_jurisdiction,
            road_ownership=road_ownership,
            is_ambiguous=is_ambiguous,
            ambiguity_reason=ambiguity_reason,
            clarification_questions=clarifications,
        )
