from typing import Any, Dict, List, Optional

from app.ai.complaint_generator import generate_formal_complaint
from app.authority.authority_resolver import AuthorityResolver
from app.authority.registry import AuthorityRegistry
from app.authority.schemas import SubmissionContext
from app.core.config import Settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError, ValidationError
from app.database.models import LocationInfo


class CivicXMcpToolkit:
    """
    Unified, adapter-backed MCP tool layer exposing all 8 standardized CivicX operations
    under strict citizen authentication, ownership verification, and confirmation gates.
    Never creates per-state servers or bypasses government authorization.
    """

    TOOL_NAMES: tuple[str, ...] = (
        "detect_authority",
        "get_supported_categories",
        "get_required_fields",
        "retrieve_official_guidelines",
        "prepare_complaint",
        "get_submission_channels",
        "submit_complaint",
        "track_complaint",
    )

    def __init__(
        self,
        settings: Settings,
        registry: AuthorityRegistry,
        resolver: AuthorityResolver,
        repo: Any,
        rag_retriever: Optional[Any] = None,
    ) -> None:
        self._settings = settings
        self._registry = registry
        self._resolver = resolver
        self._repo = repo
        self._rag = rag_retriever

    def list_tools(self) -> List[Dict[str, str]]:
        return [{"name": name} for name in self.TOOL_NAMES]

    def _require_authenticated_user(self, user_id: str) -> Dict[str, Any]:
        if not str(user_id or "").strip():
            raise AuthenticationError("Authenticated citizen user_id is required.")
        user = self._repo.get_user_by_id(user_id)
        if not user:
            raise AuthenticationError("Authenticated user not found.")
        return user

    def detect_authority(
        self,
        issue_type: str,
        sector: str,
        latitude: float,
        longitude: float,
        state: Optional[str] = None,
        city: Optional[str] = None,
        preferred_authority_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        location = LocationInfo(
            latitude=latitude,
            longitude=longitude,
            formatted_address=", ".join(p for p in (city, state) if p) or "GPS coordinates",
            city=city,
            state=state,
        )
        res = self._resolver.resolve(
            issue_type=issue_type,
            sector=sector,
            location=location,
            settings=self._settings,
            preferred_authority_id=preferred_authority_id,
        )
        return res.model_dump(mode="json")

    def get_supported_categories(self, authority_id: str) -> List[Dict[str, str]]:
        adapter = self._registry.get(authority_id)
        return adapter.get_supported_categories()

    def get_required_fields(self, authority_id: str, category: Optional[str] = None) -> List[str]:
        adapter = self._registry.get(authority_id)
        return adapter.get_required_fields(category)

    def retrieve_official_guidelines(self, authority_id: str, query: str, top_k: int = 4) -> Dict[str, Any]:
        self._registry.get(authority_id)
        if not self._rag:
            return {"status": "unavailable", "sources": []}
        res = self._rag.retrieve_for_authority(authority_id=authority_id, query=query, top_k=top_k)
        return {"status": res.status, "sources": [s.model_dump(mode="json") for s in res.sources]}

    def prepare_complaint(
        self,
        user_id: str,
        authority_id: str,
        vision_data: Dict[str, Any],
        location: LocationInfo,
        groq_client: Optional[Any] = None,
    ) -> Dict[str, Any]:
        self._require_authenticated_user(user_id)
        adapter = self._registry.get(authority_id)
        mapping = adapter.map_issue(vision_data["issue_type"], vision_data["sector"])
        if mapping is None:
            raise ValidationError(f"Authority '{authority_id}' does not support issue '{vision_data['issue_type']}'.")
        rag_docs = []
        if self._rag:
            rag_res = self._rag.retrieve_for_authority(
                authority_id=authority_id,
                query=f"{vision_data['issue_label']} {mapping.category_name}",
            )
            rag_docs = rag_res.sources
        return generate_formal_complaint(
            vision_data=vision_data,
            location=location,
            authority_name=adapter.metadata.authority_name,
            category_id=mapping.category_id,
            category_name=mapping.category_name,
            required_fields=adapter.get_required_fields(mapping.category_id),
            rag_docs=rag_docs,
            settings=self._settings,
            groq_client=groq_client,
        )

    def get_submission_channels(self, authority_id: Optional[str] = None) -> List[Dict[str, Any]]:
        adapters = [self._registry.get(authority_id)] if authority_id else self._registry.list_adapters()
        return [
            {
                "authority_id": a.metadata.authority_id,
                "authority_name": a.metadata.authority_name,
                "submission_method": a.metadata.submission_method.value,
                "configured": a.is_configured(self._settings),
                "supports_status_retrieval": a.metadata.supports_status_retrieval,
                "portal_url": a.metadata.official_portal_url,
            }
            for a in adapters
        ]

    def submit_complaint(
        self,
        user_id: str,
        authority_id: str,
        context: SubmissionContext,
        confirmed: bool = False,
    ) -> Dict[str, Any]:
        self._require_authenticated_user(user_id)
        if str(context.user_id) != str(user_id):
            raise PermissionDeniedError("Cross-user submission via MCP tool is prohibited.")
        if not confirmed:
            raise ValidationError("Explicit citizen confirmation (confirmed=True) is required before submission.")
        adapter = self._registry.get(authority_id)
        validation = adapter.validate_complaint(context)
        if not validation["valid"]:
            raise ValidationError("; ".join(validation["errors"]))
        outcome = adapter.submit_complaint(context, self._settings)
        return outcome.model_dump(mode="json")

    def track_complaint(self, user_id: str, internal_complaint_id: str) -> Dict[str, Any]:
        user = self._require_authenticated_user(user_id)
        rec = self._repo.get_complaint_by_internal_id(internal_complaint_id, user_id)
        if not rec:
            raise PermissionDeniedError("Complaint not found or owned by another user.")
        adapter = self._registry.get(rec["authority_id"])
        outcome = adapter.fetch_status(rec.get("government_id") or "", user, self._settings)
        return outcome.model_dump(mode="json")
