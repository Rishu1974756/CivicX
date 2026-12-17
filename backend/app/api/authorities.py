from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.ai.taxonomy import CANONICAL_ISSUES, CANONICAL_SECTORS, list_sectors_payload
from app.authority.authority_resolver import AuthorityResolver
from app.authority.registry import AuthorityRegistry
from app.core.config import Settings, get_settings
from app.core.exceptions import ValidationError
from app.database.models import LocationInfo
from app.dependencies import (
    get_authority_registry,
    get_authority_resolver,
    get_rag_retriever,
    get_repository,
)
from app.services.gps_service import reverse_geocode


router = APIRouter(prefix="/api/authorities", tags=["Authorities"])


class ResolveAuthorityRequest(BaseModel):
    issue_type: str
    sector: Optional[str] = None
    latitude: float
    longitude: float
    gps_accuracy: Optional[float] = None
    state: Optional[str] = None
    city: Optional[str] = None
    preferred_authority_id: Optional[str] = None
    road_ownership: Optional[str] = None
    jurisdiction_type: Optional[str] = None


@router.get("")
def list_authorities(
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """List all registered civic authorities, coverage, integration modes, and configuration status."""
    return {
        "authorities": registry.list_metadata(settings=settings),
        "total": len(registry.list_adapters()),
    }


@router.get("/states")
def list_states(repo=Depends(get_repository)):
    """Return verified ISO-3166-2:IN registry of all 28 Indian States and 8 Union Territories."""
    if hasattr(repo, "list_states"):
        rows = repo.list_states()
        if rows:
            return {"states": rows, "total": len(rows)}
    from app.database.seeds.india_geo import INDIA_STATES_AND_UTS

    rows = [{"id": s["_id"], **s} for s in INDIA_STATES_AND_UTS]
    return {"states": rows, "total": len(rows)}


@router.get("/cities")
def list_cities(
    state_id: Optional[str] = Query(default=None),
    repo=Depends(get_repository),
):
    """Return verified reference Indian city and ULB records optionally filtered by state_id."""
    if hasattr(repo, "list_cities"):
        rows = repo.list_cities(state_id=state_id)
        if rows or state_id:
            return {"cities": rows, "total": len(rows)}
    from app.database.seeds.india_geo import INDIA_MAJOR_CITIES

    rows = [
        {"id": c["_id"], **c}
        for c in INDIA_MAJOR_CITIES
        if state_id is None or c["state_id"] == state_id
    ]
    return {"cities": rows, "total": len(rows)}


@router.get("/integrations")
def list_authority_integrations(
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """List configured, portal-only, and documented government integration adapters."""
    from app.api.integrations import build_integrations_payload

    return build_integrations_payload(registry=registry, settings=settings)


@router.get("/sectors")
def list_sectors():
    """Return canonical civic sectors and issue taxonomy supported by AI detection."""
    return {
        "sectors": list_sectors_payload(),
        "issues": [
            {
                "id": item.id,
                "sector": item.sector,
                "label": item.label,
                "description": item.description,
            }
            for item in CANONICAL_ISSUES.values()
        ],
    }


@router.post("/resolve")
def resolve_authority(
    payload: ResolveAuthorityRequest,
    resolver: AuthorityResolver = Depends(get_authority_resolver),
    settings: Settings = Depends(get_settings),
):
    """Deterministically resolve eligible authorities for an issue + location without LLM guessing."""
    issue_def = CANONICAL_ISSUES.get(payload.issue_type)
    if not issue_def:
        raise ValidationError(f"Unknown canonical issue_type '{payload.issue_type}'.")

    sector = payload.sector or issue_def.sector
    if sector not in CANONICAL_SECTORS:
        raise ValidationError(f"Unknown sector '{sector}'.")

    if payload.state or payload.city:
        location = LocationInfo(
            latitude=payload.latitude,
            longitude=payload.longitude,
            gps_accuracy=payload.gps_accuracy,
            formatted_address=", ".join(p for p in (payload.city, payload.state) if p) or "Manual coordinates",
            city=payload.city,
            state=payload.state,
        )
    else:
        location = reverse_geocode(
            latitude=payload.latitude,
            longitude=payload.longitude,
            settings=settings,
            gps_accuracy=payload.gps_accuracy,
        )

    resolution = resolver.resolve(
        issue_type=payload.issue_type,
        sector=sector,
        location=location,
        settings=settings,
        preferred_authority_id=payload.preferred_authority_id,
        road_ownership=payload.road_ownership,
        jurisdiction_type=payload.jurisdiction_type,
    )
    return {
        "location": location.model_dump(mode="json"),
        "resolution": resolution.model_dump(mode="json"),
    }


@router.get("/registry")
def get_all_india_registry():
    """Return the verified All-India Government API & Portal Registry summary (28 States, 8 UTs, Central)."""
    import json
    from app.core.config import PROJECT_ROOT

    reg_path = PROJECT_ROOT / "government_api_registry" / "registry.json"
    if not reg_path.exists():
        return {"registry_version": "2.0.0", "summary": {}, "entries": [], "registry": {"coverage_summary": {}, "entries": []}}
    data = json.loads(reg_path.read_text(encoding="utf-8"))
    summary = data.get("summary") or {}
    return {
        "registry_version": data.get("registry_version", "2.0.0"),
        "verified_date": data.get("verified_date"),
        "summary": summary,
        "entries": data.get("entries", []),
        "registry": {
            "version": data.get("registry_version", "2.0.0"),
            "last_verified_date": data.get("verified_date"),
            "coverage_summary": {
                "states_covered": summary.get("states", 28),
                "union_territories_covered": summary.get("union_territories", 8),
                "central_platforms": summary.get("central_departments", 5),
                "shared_providers": summary.get("shared_providers", 3),
                "verified_municipalities": summary.get("verified_municipalities", 15),
            },
            "entries": data.get("entries", []),
        },
    }


@router.get("/{authority_id}/guidelines")
def get_authority_guidelines(
    authority_id: str,
    query: str = Query(..., min_length=2, max_length=300),
    k: int = Query(4, ge=1, le=8),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    retriever=Depends(get_rag_retriever),
):
    """Retrieve verified RAG documentation chunks strictly scoped to the requested authority."""
    adapter = registry.get(authority_id)
    if retriever is None:
        return {
            "authority_id": authority_id,
            "authority_name": adapter.metadata.authority_name,
            "rag_status": "unavailable",
            "sources": [],
        }

    result = retriever.retrieve_for_authority(authority_id=authority_id, query=query, top_k=k)
    return {
        "authority_id": authority_id,
        "authority_name": adapter.metadata.authority_name,
        "rag_status": result.status,
        "sources": [s.model_dump(mode="json") for s in result.sources],
    }
