from typing import Any, Dict, List

from fastapi import APIRouter, Depends

from app.authority.registry import AuthorityRegistry
from app.core.config import Settings, get_settings
from app.dependencies import get_authority_registry


router = APIRouter(prefix="/api/integrations", tags=["Integrations"])


def build_integrations_payload(registry: AuthorityRegistry, settings: Settings) -> Dict[str, Any]:
    """Return honest capability & authorization status for all CivicX government integrations."""
    items: List[Dict[str, Any]] = []
    for adapter in sorted(registry.list_adapters(), key=lambda a: (-a.metadata.priority, a.metadata.authority_name)):
        meta = adapter.metadata
        configured = adapter.is_configured(settings)
        custom_status = getattr(adapter, "access_status", None)
        if custom_status:
            access_status = custom_status
        elif meta.submission_method.value == "official_api":
            access_status = "authorized" if configured else "approval_required"
        elif meta.submission_method.value == "official_portal_handoff":
            access_status = "portal_only"
        elif meta.submission_method.value == "manual_submission_assistance":
            access_status = "email_accepted" if configured else "disabled"
        else:
            access_status = "documented"

        items.append(
            {
                "id": meta.authority_id,
                "name": meta.authority_name,
                "adapter_key": meta.authority_id,
                "submission_method": meta.submission_method.value,
                "supports_image": meta.image_requirements.required or meta.image_requirements.requires_public_url,
                "supports_gps": meta.gps_requirements.required,
                "supports_tracking": meta.supports_status_retrieval,
                "access_status": access_status,
                "enabled": configured,
                "portal_url": meta.official_portal_url,
                "documentation_ref": meta.official_documentation_ref,
                "credential_env_vars": list(meta.auth_requirements.env_vars),
            }
        )

    return {"integrations": items, "total": len(items)}


@router.get("")
def list_integrations(
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """List verified, documented, portal-only, and approval-required integration channels."""
    return build_integrations_payload(registry=registry, settings=settings)
