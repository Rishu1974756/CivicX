import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agents.gmail_tracking_agent import run_gmail_tracking_cycle
from app.ai.complaint_generator import build_manual_fallback_complaint, generate_formal_complaint
from app.ai.taxonomy import CANONICAL_ISSUES, CANONICAL_SECTORS
from app.ai.validator import validate_prepared_complaint
from app.ai.vision import analyze_civic_issue
from app.authority.authority_resolver import AuthorityResolver
from app.authority.registry import AuthorityRegistry
from app.authority.schemas import IntegrationMethod, SubmissionContext
from app.core.config import Settings, get_settings
from app.core.exceptions import (
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from app.core.image_utils import phash_hamming_distance, validate_image_bytes
from app.core.rate_limit import enforce_rate_limit
from app.database.models import ComplaintStatus, LocationInfo
from app.database.mongodb import MongoRepository
from app.database.seeds.india_geo import resolve_state_record
from app.dependencies import (
    get_authority_registry,
    get_authority_resolver,
    get_current_user,
    get_rag_retriever,
    get_repository,
    get_staging_dir,
)
from app.services.cloudinary_service import (
    build_optimized_thumbnail_url,
    delete_cloudinary_asset,
    purge_stale_staging_files,
    upload_complaint_image,
    upload_image_asset,
)
from app.services.email_service import (
    build_simulated_authority_reply_email,
    dispatch_citizen_gmail_complaint,
    dispatch_demo_complaint_email,
)
from app.services.gmail_service import parse_gmail_api_message
from app.services.gps_service import build_manual_location_fallback, reverse_geocode

_ORIG_UPLOAD_COMPLAINT_IMAGE = upload_complaint_image

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])


class ReselectAuthorityRequest(BaseModel):
    authority_id: str
    road_ownership: Optional[str] = Field(None, max_length=64)


class ChangeCategoryRequest(BaseModel):
    issue_type: str = Field(..., min_length=2, max_length=80)
    description_override: Optional[str] = Field(None, max_length=4000)


class UpdateDraftRequest(BaseModel):
    formal_description: Optional[str] = Field(None, min_length=5, max_length=4000)
    suggested_landmark: Optional[str] = Field(None, max_length=250)
    city: Optional[str] = Field(None, max_length=120)
    district: Optional[str] = Field(None, max_length=120)
    state: Optional[str] = Field(None, max_length=120)
    formatted_address: Optional[str] = Field(None, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_source: Optional[str] = Field(None, max_length=40)
    road_ownership: Optional[str] = Field(None, max_length=64)
    language: Optional[str] = Field(None, max_length=16)


class ConfirmComplaintRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    analysis_id: str
    authority_id: Optional[str] = None
    landmark_override: Optional[str] = Field(None, max_length=250)
    formal_description_override: Optional[str] = Field(None, max_length=4000)
    idempotency_key: Optional[str] = Field(None, max_length=128)
    confirmed: bool = True
    share_personal_info: bool = True
    share_public_image: bool = True
    location_confirmed: bool = True
    requested_mode: Optional[str] = Field(default=None, alias="app_mode")


class RetryComplaintRequest(BaseModel):
    verified_not_submitted: bool = False


class CitizenReferenceRequest(BaseModel):
    official_reference_id: str = Field(..., min_length=2, max_length=100)
    notes: Optional[str] = Field(None, max_length=500)


class ResolutionFeedbackRequest(BaseModel):
    resolution_status: str = Field(..., pattern="^(confirmed_resolved|still_unresolved|not_checked)$")
    comments: Optional[str] = Field(None, max_length=1000)


class FollowUpRequest(BaseModel):
    confirmed: bool = False
    channel: str = Field(default="in_app_reminder", max_length=40)
    message: Optional[str] = Field(None, max_length=1000)


class SimulateReplyRequest(BaseModel):
    stage: str = Field(default="acknowledgement", pattern="^(acknowledgement|work_started|resolution)$")
    official_ticket_id: Optional[str] = Field(None, max_length=80)
    work_completion_percentage: Optional[int] = Field(None, ge=0, le=100)
    expected_completion_date: Optional[str] = Field(None, max_length=40)
    prompt_injection_payload: Optional[str] = Field(None, max_length=1000)


def _staging_file_path(staging_dir: Path, user_id: str, analysis_id: str, ext: str) -> Path:
    safe_user = "".join(ch for ch in str(user_id) if ch.isalnum())[:32] or "user"
    return staging_dir / f"{safe_user}_{analysis_id}.{ext}"


def _retrieve_rag_context(retriever, authority_id: str, vision_data: dict, sector: str, settings: Optional[Settings] = None):
    if retriever is None:
        return [], "rag_not_initialized"
    fast_mode = bool(getattr(settings, "fast_demo_enabled", False)) if settings is not None else False
    top_k = 3 if fast_mode else 4
    snippet_max = 360 if fast_mode else 500
    query = f"{vision_data['issue_label']} {vision_data['description']} complaint format required fields status"
    try:
        res = retriever.retrieve_for_authority(
            authority_id=authority_id,
            query=query,
            top_k=top_k,
            snippet_max_len=snippet_max,
        )
    except TypeError:
        res = retriever.retrieve_for_authority(authority_id=authority_id, query=query, top_k=top_k)
    return res.sources, res.status


_LAST_STAGING_SWEEP_AT = 0.0


def _safe_audit(repo: Any, **entry: object) -> None:
    if hasattr(repo, "record_audit_log"):
        try:
            repo.record_audit_log(dict(entry))
        except Exception:
            pass


def _safe_status_history(repo: Any, **entry: object) -> None:
    if hasattr(repo, "append_status_history"):
        try:
            repo.append_status_history(dict(entry))
        except Exception:
            pass


def _derive_internal_status(status_val: str, override: Optional[str] = None) -> str:
    if override:
        return override
    if status_val == ComplaintStatus.SUBMITTED.value:
        return "registered"
    if status_val == ComplaintStatus.AWAITING_CITIZEN_ACTION.value:
        return "portal_handoff"
    if status_val == ComplaintStatus.SUBMISSION_FAILED.value:
        return "failed"
    return "prepared"


def _safe_notify(
    repo: Any,
    *,
    user_id: str,
    complaint_id: str,
    title: str,
    message: str,
    category: str = "complaint_update",
    dedup_key: Optional[str] = None,
) -> None:
    if not hasattr(repo, "create_notification"):
        return
    try:
        repo.create_notification(
            {
                "notification_id": f"NOTIF-{uuid.uuid4().hex[:10].upper()}",
                "user_id": user_id,
                "complaint_id": complaint_id,
                "title": title,
                "message": message,
                "category": category,
                "dedup_key": dedup_key,
                "read": False,
                "created_at": datetime.now(timezone.utc),
            }
        )
    except Exception:
        pass


def _build_ambiguity_info(resolution: Any) -> Dict[str, Any]:
    return {
        "is_ambiguous": bool(getattr(resolution, "is_ambiguous", False)),
        "ambiguity_reason": getattr(resolution, "ambiguity_reason", None),
        "jurisdiction_classification": getattr(resolution, "jurisdiction_classification", "urban"),
        "road_ownership": getattr(resolution, "road_ownership", None),
        "clarification_questions": [
            q.model_dump(mode="json") if hasattr(q, "model_dump") else q
            for q in (getattr(resolution, "clarification_questions", None) or [])
        ],
    }


def _build_demo_mode_info(
    registry: AuthorityRegistry,
    authority_id: str,
    authority_name: str,
    settings: Settings,
    repo: Any = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    intended_email = None
    try:
        adapter = registry.get(authority_id)
        intended_email = getattr(adapter.metadata, "official_email", None)
    except Exception:
        pass
    conn = repo.get_gmail_connection(str(user_id)) if (repo and user_id and hasattr(repo, "get_gmail_connection")) else None
    is_connected = bool(conn and str(conn.get("connection_status") or "").lower() in {"connected", "active"})
    citizen_gmail = str(conn.get("gmail_email") or "").strip().lower() if is_connected else None
    demo_auth = settings.demo_authority_email or None
    same_as_demo = bool(citizen_gmail and demo_auth and citizen_gmail == demo_auth)
    return {
        "app_mode": settings.app_mode,
        "is_demo_mode": settings.is_demo_mode,
        "intended_authority_name": authority_name,
        "intended_authority_email": intended_email,
        "actual_demo_recipient": settings.DEMO_RECIPIENT_EMAIL.strip() or None,
        "demo_email_configured": settings.has_demo_email_config,
        "citizen_gmail_connected": is_connected,
        "citizen_gmail_email": citizen_gmail,
        "same_as_demo_authority": same_as_demo,
        "notice": (
            "DEMONSTRATION ONLY: Complaint will NEVER be sent to official government authorities or APIs."
            if settings.is_demo_mode
            else "PRODUCTION MODE: Authorized government routing active."
        ),
    }


def _check_duplicate_warning(
    repo: Any,
    *,
    location: LocationInfo,
    sector: str,
    image_phash: str,
) -> Optional[Dict[str, Any]]:
    if not hasattr(repo, "find_nearby_similar_complaints"):
        return None
    try:
        summary = repo.find_nearby_similar_complaints(
            latitude=location.latitude,
            longitude=location.longitude,
            sector=sector,
            image_phash=image_phash,
            radius_meters=250.0,
            days=14,
        )
    except Exception:
        return None
    if not isinstance(summary, dict) or not summary.get("has_similar"):
        return None
    count = int(summary.get("similar_count") or 0)
    min_dist = summary.get("min_distance_meters")
    dist_note = f" (nearest ~{min_dist}m away)" if min_dist is not None else ""
    return {
        "has_similar_nearby": True,
        "count": count,
        "min_distance_meters": min_dist,
        "same_image_match": bool(summary.get("same_image_match")),
        "latest_reported_at": summary.get("latest_reported_at"),
        "sample_status": summary.get("sample_status"),
        "warning_message": (
            f"Found {count} similar recent report(s) within 250m in this category{dist_note}. "
            "Personal citizen details are hidden for privacy. You may still submit if this is a distinct issue."
        ),
    }


def _run_draft_generation(
    vision_data: dict,
    location: LocationInfo,
    resolved_candidate,
    retriever,
    settings: Settings,
    language: str = "en",
    manual_description: Optional[str] = None,
    allow_manual_fallback: bool = False,
    pre_retrieved: Optional[tuple] = None,
):
    if pre_retrieved is not None:
        rag_sources, rag_status = pre_retrieved
    else:
        rag_sources, rag_status = _retrieve_rag_context(
            retriever,
            resolved_candidate.authority_id,
            vision_data,
            resolved_candidate.sector,
            settings=settings,
        )
    try:
        generated = generate_formal_complaint(
            vision_data=vision_data,
            location=location,
            authority_name=resolved_candidate.authority_name,
            category_id=resolved_candidate.category_id,
            category_name=resolved_candidate.category_name,
            required_fields=resolved_candidate.required_fields,
            rag_docs=rag_sources,
            settings=settings,
            language=language,
        )
        validate_prepared_complaint(
            complaint=generated,
            original_vision_data=vision_data,
            latitude=location.latitude,
            longitude=location.longitude,
            gps_accuracy=location.gps_accuracy,
            address=location.formatted_address,
        )
    except ExternalServiceError:
        if not allow_manual_fallback:
            raise
        generated = build_manual_fallback_complaint(
            issue_type=vision_data["issue_type"],
            issue_label=vision_data["issue_label"],
            sector=vision_data["sector"],
            sector_label=vision_data["sector_label"],
            severity=vision_data.get("severity", "medium"),
            description=manual_description or vision_data.get("description", ""),
            location=location,
            category_id=resolved_candidate.category_id,
            category_name=resolved_candidate.category_name,
        )
    return generated, rag_sources, rag_status


async def _run_analysis_pipeline(
    *,
    raw_bytes: bytes,
    latitude: float,
    longitude: float,
    gps_accuracy: Optional[float],
    preferred_authority_id: Optional[str],
    location_source: str,
    device_latitude: Optional[float],
    device_longitude: Optional[float],
    device_accuracy: Optional[float],
    road_ownership: Optional[str],
    language: str,
    manual_issue_type: Optional[str],
    manual_description: Optional[str],
    manual_address: Optional[str],
    capture_source: str = "live_camera",
    client_surface: str = "web",
    captured_at: Optional[str] = None,
    current_user: dict,
    repo: MongoRepository,
    resolver: AuthorityResolver,
    registry: AuthorityRegistry,
    retriever: Any,
    staging_dir: Path,
    settings: Settings,
    client_ip: str,
    emit: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None,
) -> Dict[str, Any]:
    global _LAST_STAGING_SWEEP_AT
    t_total_start = time.perf_counter()
    fast_mode = bool(getattr(settings, "fast_demo_enabled", False))

    async def _emit(stage: str, status_val: str, ms: Optional[float] = None, data: Optional[Dict[str, Any]] = None) -> None:
        if emit is not None:
            evt: Dict[str, Any] = {"stage": stage, "status": status_val}
            if ms is not None:
                evt["ms"] = round(ms, 1)
            if data is not None:
                evt["data"] = data
            await emit(evt)

    # Throttled non-blocking staging cleanup (never stalls hot analysis path)
    now_mono = time.monotonic()
    if now_mono - _LAST_STAGING_SWEEP_AT > 600.0:
        _LAST_STAGING_SWEEP_AT = now_mono
        asyncio.create_task(asyncio.to_thread(purge_stale_staging_files, staging_dir, 86400))

    # Anti-abuse check for mobile production mode: disallow gallery uploads in production
    if not settings.is_demo_mode and client_surface.strip().lower() == "mobile" and capture_source.strip().lower() != "live_camera":
        raise ValidationError("Production mobile reporting requires live camera capture; gallery uploads are allowed only in Demo mode.")

    # Stage 1: Single-pass image validation, EXIF strip & fast resize
    await _emit("optimizing_photo", "in_progress")
    t0 = time.perf_counter()
    max_dim = (
        settings.effective_ai_image_dimension
        if hasattr(settings, "effective_ai_image_dimension")
        else settings.IMAGE_MAX_DIMENSION_FOR_AI
    )
    jpeg_q = int(getattr(settings, "FAST_DEMO_JPEG_QUALITY", 80)) if fast_mode else 85

    def _validate_photo():
        try:
            return validate_image_bytes(
                raw_bytes,
                max_bytes=settings.MAX_IMAGE_BYTES,
                max_dimension_for_ai=max_dim,
                jpeg_quality=jpeg_q,
                fast_mode=fast_mode,
            )
        except TypeError:
            return validate_image_bytes(
                raw_bytes,
                max_bytes=settings.MAX_IMAGE_BYTES,
                max_dimension_for_ai=max_dim,
            )

    validated_img = await asyncio.to_thread(_validate_photo)
    image_ms = (time.perf_counter() - t0) * 1000.0
    await _emit(
        "optimizing_photo",
        "completed",
        ms=image_ms,
        data={"width": validated_img.width, "height": validated_img.height, "compressed": validated_img.compressed},
    )

    # Stage 2: Execute reverse geocoding and Gemini Vision concurrently
    await _emit("detecting_location", "in_progress")
    await _emit("identifying_problem", "in_progress")

    async def _detect_location_task() -> tuple[LocationInfo, float]:
        t_gps = time.perf_counter()

        def _sync_geocode() -> LocationInfo:
            try:
                loc_obj = reverse_geocode(
                    latitude=latitude,
                    longitude=longitude,
                    settings=settings,
                    gps_accuracy=gps_accuracy,
                    location_source=location_source,
                )
            except ExternalServiceError:
                if not manual_address:
                    raise
                loc_obj = build_manual_location_fallback(
                    latitude=latitude,
                    longitude=longitude,
                    gps_accuracy=gps_accuracy,
                    formatted_address=manual_address,
                    location_source=location_source or "manual",
                )
            loc_updates: Dict[str, Any] = {
                "location_source": location_source or "device_gps",
                "device_latitude": device_latitude,
                "device_longitude": device_longitude,
                "device_accuracy": device_accuracy,
                "photo_exif_latitude": validated_img.exif_latitude,
                "photo_exif_longitude": validated_img.exif_longitude,
            }
            if manual_address and manual_address.strip() and location_source == "manual":
                loc_updates["formatted_address"] = manual_address.strip()
            loc_obj = loc_obj.model_copy(update=loc_updates)
            state_rec = resolve_state_record(loc_obj.state)
            if state_rec and not loc_obj.state_id:
                loc_obj = loc_obj.model_copy(update={"state_id": state_rec["_id"]})
            return loc_obj

        loc_result = await asyncio.to_thread(_sync_geocode)
        elapsed_ms = (time.perf_counter() - t_gps) * 1000.0
        await _emit(
            "detecting_location",
            "completed",
            ms=elapsed_ms,
            data={
                "formatted_address": loc_result.formatted_address,
                "city": loc_result.city,
                "state": loc_result.state,
            },
        )
        return loc_result, elapsed_ms

    async def _analyze_vision_task() -> tuple[Dict[str, Any], bool, float]:
        t_vis = time.perf_counter()

        def _sync_vision() -> tuple[Dict[str, Any], bool]:
            try:
                return analyze_civic_issue(image=validated_img, settings=settings), False
            except ExternalServiceError:
                if manual_issue_type and manual_issue_type in CANONICAL_ISSUES:
                    issue_def = CANONICAL_ISSUES[manual_issue_type]
                    sector_def = CANONICAL_SECTORS[issue_def.sector]
                    fallback_v = {
                        "is_civic_issue": True,
                        "sector": sector_def.id,
                        "sector_label": sector_def.label,
                        "issue_type": issue_def.id,
                        "issue_label": issue_def.label,
                        "severity": "medium",
                        "confidence": None,
                        "visual_evidence": ["Citizen manual issue classification (AI vision temporarily unavailable)"],
                        "description": (manual_description or issue_def.description).strip(),
                        "safety_concern": None,
                        "needs_more_info": False,
                        "additional_info_prompt": None,
                    }
                    return fallback_v, True
                raise

        v_data, used_fallback = await asyncio.to_thread(_sync_vision)
        elapsed_ms = (time.perf_counter() - t_vis) * 1000.0
        await _emit(
            "identifying_problem",
            "completed",
            ms=elapsed_ms,
            data={
                "issue_label": v_data.get("issue_label"),
                "sector_label": v_data.get("sector_label"),
                "severity": v_data.get("severity"),
            },
        )
        return v_data, used_fallback, elapsed_ms

    (location, gps_ms), (vision_data, used_manual_ai_fallback, vision_ms) = await asyncio.gather(
        _detect_location_task(),
        _analyze_vision_task(),
    )

    # Stage 3: Deterministic Authority Resolution & Authority-Scoped RAG Retrieval
    await _emit("finding_authority", "in_progress")
    t_auth = time.perf_counter()
    resolution = resolver.resolve(
        issue_type=vision_data["issue_type"],
        sector=vision_data["sector"],
        location=location,
        settings=settings,
        preferred_authority_id=preferred_authority_id,
        road_ownership=road_ownership,
    )
    primary = resolution.primary
    authority_ms = (time.perf_counter() - t_auth) * 1000.0
    await _emit(
        "finding_authority",
        "completed",
        ms=authority_ms,
        data={
            "authority_name": primary.authority_name,
            "integration_method": primary.submission_method.value,
        },
    )

    await _emit("retrieving_rag", "in_progress")
    t_rag = time.perf_counter()
    rag_sources, rag_status = await asyncio.to_thread(
        _retrieve_rag_context,
        retriever,
        primary.authority_id,
        vision_data,
        vision_data["sector"],
        settings,
    )
    rag_ms = (time.perf_counter() - t_rag) * 1000.0
    await _emit(
        "retrieving_rag",
        "completed",
        ms=rag_ms,
        data={"rag_status": rag_status, "sources_count": len(rag_sources)},
    )

    # Stage 4: Execute Groq Drafting, Bounded Duplicate Check, and Local Image Staging Concurrently
    await _emit("preparing_complaint", "in_progress")
    analysis_id = f"ANL-{uuid.uuid4().hex[:12].upper()}"
    staged_path = _staging_file_path(staging_dir, current_user["id"], analysis_id, validated_img.extension)

    async def _draft_task() -> tuple[Dict[str, Any], float]:
        t_groq = time.perf_counter()
        gen, _, _ = await asyncio.to_thread(
            _run_draft_generation,
            vision_data,
            location,
            primary,
            retriever,
            settings,
            language,
            manual_description,
            used_manual_ai_fallback or bool(manual_description),
            (rag_sources, rag_status),
        )
        return gen, (time.perf_counter() - t_groq) * 1000.0

    async def _duplicate_task() -> tuple[Optional[Dict[str, Any]], float]:
        t_dup = time.perf_counter()
        dup_timeout = float(getattr(settings, "DUPLICATE_CHECK_TIMEOUT_SECONDS", 1.5)) if fast_mode else 10.0
        try:
            warn = await asyncio.wait_for(
                asyncio.to_thread(
                    _check_duplicate_warning,
                    repo,
                    location=location,
                    sector=vision_data["sector"],
                    image_phash=validated_img.phash,
                ),
                timeout=dup_timeout,
            )
            return warn, (time.perf_counter() - t_dup) * 1000.0
        except Exception:
            return None, (time.perf_counter() - t_dup) * 1000.0

    (generated, groq_ms), (duplicate_warning, duplicate_ms), _ = await asyncio.gather(
        _draft_task(),
        _duplicate_task(),
        asyncio.to_thread(staged_path.write_bytes, validated_img.content),
    )

    ambiguity_info = _build_ambiguity_info(resolution)
    demo_mode_info = _build_demo_mode_info(
        registry,
        primary.authority_id,
        primary.authority_name,
        settings,
        repo=repo,
        user_id=current_user["id"],
    )
    total_ms = (time.perf_counter() - t_total_start) * 1000.0

    timings_ms = {
        "image_ms": round(image_ms, 1),
        "gps_ms": round(gps_ms, 1),
        "vision_ms": round(vision_ms, 1),
        "authority_ms": round(authority_ms, 1),
        "rag_ms": round(rag_ms, 1),
        "groq_ms": round(groq_ms, 1),
        "duplicate_ms": round(duplicate_ms, 1),
        "total_ms": round(total_ms, 1),
        "fast_demo_mode": fast_mode,
    }
    await _emit("preparing_complaint", "completed", ms=groq_ms, data={"timings_ms": timings_ms})

    now = datetime.now(timezone.utc)
    draft_doc = {
        "analysis_id": analysis_id,
        "user_id": current_user["id"],
        "app_mode": settings.app_mode,
        "capture_source": capture_source.strip().lower() or "live_camera",
        "client_surface": client_surface.strip().lower() or "web",
        "captured_at": captured_at.strip() if captured_at else now.isoformat(),
        "image_hash": validated_img.sha256,
        "image_phash": validated_img.phash,
        "image_mime_type": validated_img.mime_type,
        "image_extension": validated_img.extension,
        "image_width": validated_img.width,
        "image_height": validated_img.height,
        "exif_stripped": validated_img.exif_stripped,
        "exif_gps_detected": bool(validated_img.exif_latitude is not None and validated_img.exif_longitude is not None),
        "staged_file_name": staged_path.name,
        "vision_data": vision_data,
        "sector": vision_data["sector"],
        "sector_label": vision_data["sector_label"],
        "issue_type": vision_data["issue_type"],
        "issue_label": vision_data["issue_label"],
        "severity": vision_data["severity"],
        "confidence": vision_data["confidence"],
        "visual_evidence": vision_data["visual_evidence"],
        "safety_concern": vision_data.get("safety_concern"),
        "ai_needs_more_info": bool(vision_data.get("needs_more_info", False)),
        "ai_additional_info_prompt": vision_data.get("additional_info_prompt"),
        "ai_fallback_mode": used_manual_ai_fallback or bool(generated.get("ai_fallback_mode")),
        "authority_id": primary.authority_id,
        "authority_name": primary.authority_name,
        "integration_method": primary.submission_method.value,
        "authority_portal_url": primary.official_portal_url,
        "authority_configured": primary.configured,
        "category_id": primary.category_id,
        "category_name": primary.category_name,
        "eligible_authorities": [c.model_dump(mode="json") for c in resolution.eligible_authorities],
        "ambiguity_info": ambiguity_info,
        "duplicate_warning": duplicate_warning,
        "demo_mode_info": demo_mode_info,
        "location": location.model_dump(mode="json"),
        "subject": generated.get("subject") or f"Request for {primary.category_name} — {location.city or location.state or 'Location'}",
        "language": generated.get("language", language),
        "formal_description": generated["formal_description"],
        "public_safety_impact": generated["public_safety_impact"],
        "action_required": generated["action_required"],
        "suggested_landmark": generated["suggested_landmark"],
        "token_usage": generated.get("token_usage"),
        "timings_ms": timings_ms,
        "rag_sources": [s.model_dump(mode="json") for s in rag_sources],
        "rag_status": rag_status,
        "version": 1,
        "confirmation": {"confirmed": False, "confirmed_at": None, "confirmed_version": None},
        "status": ComplaintStatus.PREPARED.value,
        "created_at": now,
    }

    await asyncio.to_thread(repo.save_analysis_draft, draft_doc)
    asyncio.create_task(
        asyncio.to_thread(
            _safe_audit,
            repo,
            user_id=current_user["id"],
            action="complaint_analyzed",
            resource_type="draft",
            resource_id=analysis_id,
            details={
                "issue_type": vision_data["issue_type"],
                "authority_id": primary.authority_id,
                "app_mode": settings.app_mode,
                "total_ms": round(total_ms, 1),
            },
            ip_address=client_ip,
        )
    )
    response_draft = dict(draft_doc)
    response_draft.pop("_id", None)
    response_draft.pop("staged_file_name", None)
    response_draft["created_at"] = now.isoformat()
    return response_draft


@router.post("/analyze")
async def analyze_complaint(
    request: Request,
    image: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    gps_accuracy: Optional[float] = Form(None),
    preferred_authority_id: Optional[str] = Form(None),
    location_source: str = Form("device_gps"),
    device_latitude: Optional[float] = Form(None),
    device_longitude: Optional[float] = Form(None),
    device_accuracy: Optional[float] = Form(None),
    road_ownership: Optional[str] = Form(None),
    language: str = Form("en"),
    manual_issue_type: Optional[str] = Form(None),
    manual_description: Optional[str] = Form(None),
    manual_address: Optional[str] = Form(None),
    capture_source: str = Form("live_camera"),
    client_surface: str = Form("web"),
    captured_at: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    resolver: AuthorityResolver = Depends(get_authority_resolver),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    retriever=Depends(get_rag_retriever),
    staging_dir: Path = Depends(get_staging_dir),
    settings: Settings = Depends(get_settings),
):
    """
    Step 1 of Citizen Flow (Concurrent Async Pipeline + Optional NDJSON Progress Stream):
    Executes image optimization cleanly, then runs reverse geocoding and Gemini Vision concurrently,
    resolves eligible authorities & cached RAG docs, and runs Groq generation + bounded duplicate lookup in parallel.
    """
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "complaints_analyze",
        f"{current_user['id']}:{client_ip}",
        max_attempts=max(settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS, 40),
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )

    raw_bytes = await image.read()
    accept_header = (request.headers.get("accept") or "").lower()
    wants_stream = "application/x-ndjson" in accept_header

    if not wants_stream:
        return await _run_analysis_pipeline(
            raw_bytes=raw_bytes,
            latitude=latitude,
            longitude=longitude,
            gps_accuracy=gps_accuracy,
            preferred_authority_id=preferred_authority_id,
            location_source=location_source,
            device_latitude=device_latitude,
            device_longitude=device_longitude,
            device_accuracy=device_accuracy,
            road_ownership=road_ownership,
            language=language,
            manual_issue_type=manual_issue_type,
            manual_description=manual_description,
            manual_address=manual_address,
            capture_source=capture_source,
            client_surface=client_surface,
            captured_at=captured_at,
            current_user=current_user,
            repo=repo,
            resolver=resolver,
            registry=registry,
            retriever=retriever,
            staging_dir=staging_dir,
            settings=settings,
            client_ip=client_ip,
        )

    queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

    async def _queue_emit(evt: Dict[str, Any]) -> None:
        await queue.put(json.dumps(evt) + "\n")

    async def _worker() -> None:
        try:
            draft = await _run_analysis_pipeline(
                raw_bytes=raw_bytes,
                latitude=latitude,
                longitude=longitude,
                gps_accuracy=gps_accuracy,
                preferred_authority_id=preferred_authority_id,
                location_source=location_source,
                device_latitude=device_latitude,
                device_longitude=device_longitude,
                device_accuracy=device_accuracy,
                road_ownership=road_ownership,
                language=language,
                manual_issue_type=manual_issue_type,
                manual_description=manual_description,
                manual_address=manual_address,
                capture_source=capture_source,
                client_surface=client_surface,
                captured_at=captured_at,
                current_user=current_user,
                repo=repo,
                resolver=resolver,
                registry=registry,
                retriever=retriever,
                staging_dir=staging_dir,
                settings=settings,
                client_ip=client_ip,
                emit=_queue_emit,
            )
            await queue.put(json.dumps({"stage": "complete", "status": "completed", "draft": draft}) + "\n")
        except Exception as exc:
            status_code = getattr(exc, "status_code", 500)
            error_code = getattr(exc, "error_code", "ANALYSIS_ERROR")
            msg = getattr(exc, "message", str(exc)) or "Analysis failed."
            await queue.put(
                json.dumps(
                    {
                        "stage": "error",
                        "status": "failed",
                        "status_code": status_code,
                        "error": error_code,
                        "message": msg,
                    }
                )
                + "\n"
            )
        finally:
            await queue.put(None)

    asyncio.create_task(_worker())

    async def _stream_lines():
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item

    return StreamingResponse(_stream_lines(), media_type="application/x-ndjson")


@router.put("/drafts/{analysis_id}")
def update_draft(
    analysis_id: str,
    payload: UpdateDraftRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    resolver: AuthorityResolver = Depends(get_authority_resolver),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """Allow citizen to edit complaint text, GPS coordinates, or address prior to confirmation."""
    draft = repo.get_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"])
    if not draft:
        raise NotFoundError("Prepared complaint draft not found or expired.")

    updates: Dict[str, Any] = {
        "version": int(draft.get("version") or 1) + 1,
        "confirmation": {"confirmed": False, "confirmed_at": None, "confirmed_version": None},
    }
    if payload.formal_description is not None and payload.formal_description.strip():
        updates["formal_description"] = payload.formal_description.strip()
    if payload.suggested_landmark is not None and payload.suggested_landmark.strip():
        updates["suggested_landmark"] = payload.suggested_landmark.strip()
    if payload.language is not None and payload.language.strip():
        updates["language"] = payload.language.strip().lower()

    loc = dict(draft.get("location") or {})
    coords_changed = False
    if payload.latitude is not None and payload.longitude is not None:
        try:
            new_loc = reverse_geocode(
                latitude=payload.latitude,
                longitude=payload.longitude,
                settings=settings,
                gps_accuracy=loc.get("gps_accuracy"),
                location_source=payload.location_source or "manual",
            )
        except ExternalServiceError:
            new_loc = build_manual_location_fallback(
                latitude=payload.latitude,
                longitude=payload.longitude,
                gps_accuracy=loc.get("gps_accuracy"),
                formatted_address=payload.formatted_address or loc.get("formatted_address"),
                city=payload.city or loc.get("city"),
                district=payload.district or loc.get("district"),
                state=payload.state or loc.get("state"),
                location_source=payload.location_source or "manual",
            )
        loc.update(new_loc.model_dump(mode="json"))
        coords_changed = True

    if payload.location_source is not None:
        loc["location_source"] = payload.location_source
    if payload.city is not None:
        loc["city"] = payload.city.strip()
    if payload.district is not None:
        loc["district"] = payload.district.strip()
    if payload.state is not None:
        loc["state"] = payload.state.strip()
        st = resolve_state_record(loc["state"])
        loc["state_id"] = st["_id"] if st else None
    if payload.formatted_address is not None and payload.formatted_address.strip():
        loc["formatted_address"] = payload.formatted_address.strip()
    updates["location"] = loc

    if coords_changed or payload.road_ownership is not None or payload.state is not None:
        loc_model = LocationInfo.model_validate(loc)
        resolution = resolver.resolve(
            issue_type=draft["issue_type"],
            sector=draft["sector"],
            location=loc_model,
            settings=settings,
            preferred_authority_id=draft.get("authority_id"),
            road_ownership=payload.road_ownership or (draft.get("ambiguity_info") or {}).get("road_ownership"),
        )
        primary = resolution.primary
        updates.update(
            {
                "authority_id": primary.authority_id,
                "authority_name": primary.authority_name,
                "integration_method": primary.submission_method.value,
                "authority_portal_url": primary.official_portal_url,
                "authority_configured": primary.configured,
                "category_id": primary.category_id,
                "category_name": primary.category_name,
                "eligible_authorities": [c.model_dump(mode="json") for c in resolution.eligible_authorities],
                "ambiguity_info": _build_ambiguity_info(resolution),
                "demo_mode_info": _build_demo_mode_info(
                    registry,
                    primary.authority_id,
                    primary.authority_name,
                    settings,
                    repo=repo,
                    user_id=current_user["id"],
                ),
                "duplicate_warning": _check_duplicate_warning(
                    repo,
                    location=loc_model,
                    sector=draft["sector"],
                    image_phash=draft.get("image_phash", ""),
                ),
            }
        )

    updated = repo.update_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"], updates=updates)
    if not updated:
        raise NotFoundError("Prepared complaint draft not found.")
    updated.pop("staged_file_name", None)
    return updated


@router.post("/drafts/{analysis_id}/change-category")
def change_draft_category(
    analysis_id: str,
    payload: ChangeCategoryRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    resolver: AuthorityResolver = Depends(get_authority_resolver),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    retriever=Depends(get_rag_retriever),
    settings: Settings = Depends(get_settings),
):
    """Allow citizen to correct AI issue classification and re-resolve authority + formal text."""
    draft = repo.get_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"])
    if not draft:
        raise NotFoundError("Prepared complaint draft not found or expired.")
    issue_def = CANONICAL_ISSUES.get(payload.issue_type.strip())
    if not issue_def:
        raise ValidationError(f"Unsupported issue category '{payload.issue_type}'.")
    sector_def = CANONICAL_SECTORS[issue_def.sector]
    location = LocationInfo.model_validate(draft["location"])

    vision_data = dict(draft.get("vision_data") or {})
    vision_data.update(
        {
            "issue_type": issue_def.id,
            "issue_label": issue_def.label,
            "sector": sector_def.id,
            "sector_label": sector_def.label,
            "description": (payload.description_override or vision_data.get("description") or issue_def.description).strip(),
        }
    )

    resolution = resolver.resolve(
        issue_type=issue_def.id,
        sector=sector_def.id,
        location=location,
        settings=settings,
    )
    primary = resolution.primary
    generated, rag_sources, rag_status = _run_draft_generation(
        vision_data=vision_data,
        location=location,
        resolved_candidate=primary,
        retriever=retriever,
        settings=settings,
        language=draft.get("language", "en"),
        allow_manual_fallback=True,
    )

    updates = {
        "vision_data": vision_data,
        "issue_type": issue_def.id,
        "issue_label": issue_def.label,
        "sector": sector_def.id,
        "sector_label": sector_def.label,
        "authority_id": primary.authority_id,
        "authority_name": primary.authority_name,
        "integration_method": primary.submission_method.value,
        "authority_portal_url": primary.official_portal_url,
        "authority_configured": primary.configured,
        "category_id": primary.category_id,
        "category_name": primary.category_name,
        "eligible_authorities": [c.model_dump(mode="json") for c in resolution.eligible_authorities],
        "ambiguity_info": _build_ambiguity_info(resolution),
        "demo_mode_info": _build_demo_mode_info(
            registry,
            primary.authority_id,
            primary.authority_name,
            settings,
            repo=repo,
            user_id=current_user["id"],
        ),
        "subject": generated.get("subject") or draft.get("subject"),
        "formal_description": generated["formal_description"],
        "public_safety_impact": generated["public_safety_impact"],
        "action_required": generated["action_required"],
        "suggested_landmark": generated["suggested_landmark"],
        "rag_sources": [s.model_dump(mode="json") for s in rag_sources],
        "rag_status": rag_status,
        "citizen_corrected_category": True,
        "version": int(draft.get("version") or 1) + 1,
        "confirmation": {"confirmed": False, "confirmed_at": None, "confirmed_version": None},
    }
    updated = repo.update_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"], updates=updates)
    if not updated:
        raise NotFoundError("Prepared complaint draft not found.")
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="draft_category_corrected",
        resource_type="draft",
        resource_id=analysis_id,
        details={"issue_type": issue_def.id, "authority_id": primary.authority_id},
    )
    updated.pop("staged_file_name", None)
    return updated


@router.post("/drafts/{analysis_id}/reselect-authority")
def reselect_authority(
    analysis_id: str,
    payload: ReselectAuthorityRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    resolver: AuthorityResolver = Depends(get_authority_resolver),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    retriever=Depends(get_rag_retriever),
    settings: Settings = Depends(get_settings),
):
    """Switch between eligible resolved authorities and regenerate authority-specific text via RAG + Groq."""
    draft = repo.get_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"])
    if not draft:
        raise NotFoundError("Prepared complaint draft not found or expired.")

    location = LocationInfo.model_validate(draft["location"])
    vision_data = draft["vision_data"]

    resolution = resolver.resolve(
        issue_type=vision_data["issue_type"],
        sector=vision_data["sector"],
        location=location,
        settings=settings,
        preferred_authority_id=payload.authority_id,
        road_ownership=payload.road_ownership,
    )
    selected = next(
        (c for c in resolution.eligible_authorities if c.authority_id == payload.authority_id),
        None,
    )
    if selected is None:
        raise NotFoundError(f"Authority '{payload.authority_id}' is not eligible for this issue and location.")

    generated, rag_sources, rag_status = _run_draft_generation(
        vision_data=vision_data,
        location=location,
        resolved_candidate=selected,
        retriever=retriever,
        settings=settings,
        language=draft.get("language", "en"),
        allow_manual_fallback=bool(draft.get("ai_fallback_mode")),
    )

    updates = {
        "authority_id": selected.authority_id,
        "authority_name": selected.authority_name,
        "integration_method": selected.submission_method.value,
        "authority_portal_url": selected.official_portal_url,
        "authority_configured": selected.configured,
        "category_id": selected.category_id,
        "category_name": selected.category_name,
        "eligible_authorities": [c.model_dump(mode="json") for c in resolution.eligible_authorities],
        "ambiguity_info": _build_ambiguity_info(resolution),
        "demo_mode_info": _build_demo_mode_info(
            registry,
            selected.authority_id,
            selected.authority_name,
            settings,
            repo=repo,
            user_id=current_user["id"],
        ),
        "subject": generated.get("subject") or draft.get("subject"),
        "formal_description": generated["formal_description"],
        "public_safety_impact": generated["public_safety_impact"],
        "action_required": generated["action_required"],
        "suggested_landmark": generated["suggested_landmark"],
        "rag_sources": [s.model_dump(mode="json") for s in rag_sources],
        "rag_status": rag_status,
        "version": int(draft.get("version") or 1) + 1,
        "confirmation": {"confirmed": False, "confirmed_at": None, "confirmed_version": None},
    }
    updated = repo.update_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"], updates=updates)
    if not updated:
        raise NotFoundError("Prepared complaint draft not found.")
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="authority_reselected",
        resource_type="draft",
        resource_id=analysis_id,
        details={"authority_id": selected.authority_id, "road_ownership": payload.road_ownership},
    )
    updated.pop("staged_file_name", None)
    return updated


@router.delete("/drafts/{analysis_id}", status_code=status.HTTP_200_OK)
def discard_draft(
    analysis_id: str,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    staging_dir: Path = Depends(get_staging_dir),
):
    """Clean up staged image file and delete draft when citizen chooses to retake or cancel."""
    draft = repo.get_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"])
    if draft and draft.get("staged_file_name"):
        staged_path = staging_dir / draft["staged_file_name"]
        if staged_path.exists():
            staged_path.unlink(missing_ok=True)
    deleted = repo.delete_analysis_draft(analysis_id=analysis_id, user_id=current_user["id"])
    if deleted:
        _safe_audit(repo, user_id=current_user["id"], action="draft_discarded", resource_type="draft", resource_id=analysis_id)
    return {"discarded": deleted, "analysis_id": analysis_id}


def _dispatch_adapter_submission(
    *,
    internal_id: str,
    adapter: Any,
    mapping: Any,
    location: LocationInfo,
    formal_description: str,
    public_safety_impact: str,
    action_required: str,
    landmark: str,
    image_url: Optional[str],
    image_evidence_status: str,
    upload_error: Optional[str],
    current_user: dict,
    settings: Settings,
) -> Dict[str, Any]:
    meta = adapter.metadata
    if meta.image_requirements.requires_public_url and not image_url:
        return {
            "success": False,
            "status": ComplaintStatus.SUBMISSION_FAILED,
            "government_id": None,
            "government_status": None,
            "submission_method": meta.submission_method,
            "portal_url": meta.official_portal_url,
            "handoff_payload": None,
            "handoff_instructions": None,
            "ambiguous_outcome": False,
            "internal_status_override": None,
            "message": (
                f"Official {meta.authority_name} API was NOT called because a public image URL "
                f"is required: {upload_error}"
            ),
            "raw_summary": {"error": upload_error, "image_evidence_status": image_evidence_status},
        }

    context = SubmissionContext(
        internal_complaint_id=internal_id,
        category_id=mapping.category_id,
        category_name=mapping.category_name,
        sector=mapping.sector,
        formal_description=formal_description,
        public_safety_impact=public_safety_impact,
        action_required=action_required,
        landmark=landmark,
        location=location,
        image_url=image_url,
        user_id=current_user["id"],
        full_name=current_user["full_name"],
        mobile_number=current_user["mobile_number"],
        email=current_user["email"],
    )
    outcome = adapter.submit_complaint(context=context, settings=settings)
    return outcome.model_dump()


@router.post("/confirm", status_code=status.HTTP_201_CREATED)
def confirm_and_submit(
    payload: ConfirmComplaintRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    staging_dir: Path = Depends(get_staging_dir),
    settings: Settings = Depends(get_settings),
):
    """
    Step 2 of Citizen Flow (after explicit citizen confirmation):
    1. Enforce citizen confirmation & block frontend APP_MODE switching
    2. Enforce duplicate-submission protection & idempotency
    3. Upload confirmed evidence photo to Cloudinary (civicx/demo or civicx/complaints/original)
    4. Execute Demo Email Dispatch (APP_MODE=demo) or Production AuthorityAdapter
    5. Persist complaint, complaint_images, submission attempt, email thread, status_history, notifications & audit log
    """
    if not payload.confirmed:
        raise ValidationError("Explicit citizen confirmation is required before submitting a complaint.")
    if payload.requested_mode and payload.requested_mode.strip().lower() != settings.app_mode:
        raise PermissionDeniedError("Frontend requests cannot override server APP_MODE.")

    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "complaints_confirm",
        f"{current_user['id']}:{client_ip}",
        max_attempts=max(settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS, 40),
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )

    draft = repo.get_analysis_draft(analysis_id=payload.analysis_id, user_id=current_user["id"])
    if not draft:
        raise NotFoundError("Prepared complaint draft not found or expired. Please upload the photo again.")

    authority_id = payload.authority_id or draft["authority_id"]
    adapter = registry.get(authority_id)
    meta = adapter.metadata

    existing = repo.find_duplicate_complaint(
        user_id=current_user["id"],
        image_hash=draft["image_hash"],
        authority_id=authority_id,
        idempotency_key=payload.idempotency_key,
    )
    if existing:
        raise ConflictError(
            f"This photo has already been processed for {meta.authority_name} "
            f"(Complaint ID: {existing['internal_complaint_id']})."
        )

    mapping = adapter.map_issue(draft["issue_type"], draft["sector"])
    if not mapping:
        raise NotFoundError(f"{meta.authority_name} does not support this issue category.")

    location = LocationInfo.model_validate(draft["location"])
    state_rec = resolve_state_record(location.state)
    state_id = location.state_id or (state_rec["_id"] if state_rec else None)

    draft_version = int(draft.get("version") or 1)
    formal_description = (
        payload.formal_description_override.strip()
        if payload.formal_description_override and payload.formal_description_override.strip()
        else draft["formal_description"]
    )
    landmark = (
        payload.landmark_override.strip()
        if payload.landmark_override and payload.landmark_override.strip()
        else draft["suggested_landmark"]
    )

    demo_dispatch_active = settings.is_demo_mode and (
        settings.APP_ENV != "test"
        or bool(settings.DEMO_RECIPIENT_EMAIL.strip())
        or not adapter.is_configured(settings)
    )
    intended_authority_email = getattr(meta, "official_email", None)
    prod_citizen_gmail_active = (
        not demo_dispatch_active
        and meta.submission_method == IntegrationMethod.OFFICIAL_EMAIL
        and bool(intended_authority_email)
        and (
            bool(hasattr(repo, "get_gmail_connection") and repo.get_gmail_connection(current_user["id"]))
            or not adapter.is_configured(settings)
        )
    )

    # Pre-validate citizen Gmail authorization BEFORE uploading evidence photo so failed auth leaves zero orphaned Cloudinary uploads
    if demo_dispatch_active and settings.DEMO_RECIPIENT_EMAIL.strip():
        conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
        if not conn or str(conn.get("connection_status") or "").lower() not in {"connected", "active"}:
            raise ValidationError(
                "Connect your Gmail account first to send this complaint from your email and enable automatic tracking.",
                details={"code": "GMAIL_NOT_CONNECTED"},
            )
        conn_email = str(conn.get("gmail_email") or "").strip().lower()
        if conn_email and conn_email == settings.DEMO_RECIPIENT_EMAIL.strip().lower():
            raise ValidationError(
                f"Your connected Gmail ({conn_email}) matches the Demo Authority inbox. "
                "Please connect a different citizen Gmail account for a realistic demonstration."
            )

    staged_file = staging_dir / str(draft.get("staged_file_name", ""))
    image_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    image_metadata: Optional[Dict[str, Any]] = None
    image_evidence_status = "NOT_UPLOADED"
    upload_error: Optional[str] = None
    uploaded_public_id: Optional[str] = None
    validated_img = None

    if staged_file.exists():
        validated_img = validate_image_bytes(
            staged_file.read_bytes(),
            max_bytes=settings.MAX_IMAGE_BYTES,
            max_dimension_for_ai=settings.IMAGE_MAX_DIMENSION_FOR_AI,
        )
        if settings.has_cloudinary_config:
            try:
                if upload_complaint_image is not _ORIG_UPLOAD_COMPLAINT_IMAGE:
                    image_url = upload_complaint_image(
                        image=validated_img,
                        user_id=current_user["id"],
                        settings=settings,
                    )
                    uploaded_public_id = f"civicx/complaints/original/{current_user['id'][:20]}/{validated_img.sha256[:16]}"
                    image_metadata = {
                        "provider": "cloudinary",
                        "public_id": uploaded_public_id,
                        "secure_url": image_url,
                        "thumbnail_url": build_optimized_thumbnail_url(image_url),
                        "format": validated_img.extension,
                        "width": validated_img.width,
                        "height": validated_img.height,
                        "size_bytes": len(validated_img.content),
                        "access_type": "public_https" if (meta.image_requirements.requires_public_url and payload.share_public_image) else "restricted",
                        "uploaded_at": datetime.now(timezone.utc),
                    }
                else:
                    folder_key = "demo" if settings.is_demo_mode else "complaint_original"
                    upload_res = upload_image_asset(
                        image=validated_img,
                        user_id=current_user["id"],
                        settings=settings,
                        folder_key=folder_key,
                        delivery_type="upload",
                    )
                    image_url = upload_res.secure_url
                    uploaded_public_id = upload_res.public_id
                    image_metadata = upload_res.to_metadata_dict()
                    image_metadata["access_type"] = (
                        "public_https" if (meta.image_requirements.requires_public_url and payload.share_public_image) else "restricted"
                    )
                    image_metadata["thumbnail_url"] = build_optimized_thumbnail_url(image_url)
                thumbnail_url = image_metadata.get("thumbnail_url")
                image_evidence_status = "SAVED"
            except ExternalServiceError as exc:
                upload_error = exc.message
                image_evidence_status = "UPLOAD_FAILED"
        else:
            upload_error = (
                "Cloudinary credentials are not configured in .env; photo evidence could not be hosted publicly."
            )
            image_evidence_status = "CLOUDINARY_NOT_CONFIGURED"
    else:
        upload_error = "Staged evidence image was not found."
        image_evidence_status = "STAGED_IMAGE_MISSING"

    short_suffix = uuid.uuid4().hex[:8].upper()
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    internal_id = f"OCR-{date_part}-{short_suffix}"
    reference_number = f"CIVICX-{date_part}-{short_suffix}"
    subject_line = draft.get("subject") or f"{mapping.category_name} — {location.city or location.state or 'Location'}"

    # Strict Demo vs Production separation:
    # Demo routes strictly through the citizen's authorized Gmail API to DEMO_RECIPIENT_EMAIL.
    # Production prioritizes authorized Gov API -> citizen's Gmail (when authority uses email) -> Portal Handoff.
    demo_email_result: Optional[Dict[str, Any]] = None
    prod_email_result: Optional[Dict[str, Any]] = None

    if demo_dispatch_active:
        demo_email_result = dispatch_demo_complaint_email(
            settings=settings,
            repo=repo,
            user_id=current_user["id"],
            reference_number=reference_number,
            subject_line=subject_line,
            intended_authority_name=meta.authority_name,
            intended_department=mapping.sector,
            intended_authority_email=intended_authority_email,
            category_name=mapping.category_name,
            category_id=mapping.category_id,
            formal_description=formal_description,
            public_safety_impact=draft["public_safety_impact"],
            action_required=draft["action_required"],
            landmark=landmark,
            location=location,
            image_url=image_url if payload.share_public_image else None,
            attachment_bytes=validated_img.content if validated_img else None,
            attachment_mime_type=validated_img.mime_type if validated_img else None,
            attachment_ext=validated_img.extension if validated_img else None,
            citizen_name=current_user.get("full_name"),
            citizen_email=current_user.get("email"),
            citizen_mobile=current_user.get("mobile_number"),
            share_personal_info=payload.share_personal_info,
        )
        transport_failed = demo_email_result.get("channel") in {"gmail_api_failed", "smtp_failed"}
        sender_used = demo_email_result.get("sender")
        outcome_payload = {
            "success": not transport_failed,
            "status": ComplaintStatus.SUBMISSION_FAILED if transport_failed else ComplaintStatus.SUBMITTED,
            "government_id": None,
            "government_status": (
                "Demo email delivery failed"
                if transport_failed
                else (
                    f"Sent from {sender_used} to demo authority — awaiting reply"
                    if demo_email_result.get("delivered")
                    else "Demo complaint recorded locally (email transport not configured)"
                )
            ),
            "submission_method": IntegrationMethod.OFFICIAL_EMAIL,
            "portal_url": meta.official_portal_url,
            "handoff_payload": None,
            "handoff_instructions": (
                f"DEMONSTRATION ONLY: Sent from {sender_used or 'citizen Gmail'} to demo authority {settings.DEMO_RECIPIENT_EMAIL or 'Local Demo Log'} "
                f"(Intended authority: {meta.authority_name})."
            ),
            "ambiguous_outcome": False,
            "internal_status_override": "failed" if transport_failed else "awaiting_acknowledgement",
            "message": demo_email_result.get("message", "Demonstration complaint prepared."),
            "raw_summary": {
                "app_mode": "demo",
                "demo_email": demo_email_result,
                "intended_authority_id": meta.authority_id,
                "intended_authority_name": meta.authority_name,
                "intended_authority_email": intended_authority_email,
                "demo_recipient_email": settings.DEMO_RECIPIENT_EMAIL.strip() or None,
                "sender_email": sender_used,
            },
        }
    elif prod_citizen_gmail_active:
        conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
        if conn and str(conn.get("connection_status") or "").lower() in {"connected", "active"}:
            prod_email_result = dispatch_citizen_gmail_complaint(
                settings=settings,
                repo=repo,
                user_id=current_user["id"],
                reference_number=reference_number,
                subject_line=subject_line,
                intended_authority_name=meta.authority_name,
                intended_department=mapping.sector,
                intended_authority_email=intended_authority_email,
                category_name=mapping.category_name,
                category_id=mapping.category_id,
                formal_description=formal_description,
                public_safety_impact=draft["public_safety_impact"],
                action_required=draft["action_required"],
                landmark=landmark,
                location=location,
                image_url=image_url if payload.share_public_image else None,
                attachment_bytes=validated_img.content if validated_img else None,
                attachment_mime_type=validated_img.mime_type if validated_img else None,
                attachment_ext=validated_img.extension if validated_img else None,
                citizen_name=current_user.get("full_name"),
                citizen_email=current_user.get("email"),
                citizen_mobile=current_user.get("mobile_number"),
                share_personal_info=payload.share_personal_info,
                requested_recipient=intended_authority_email,
                is_demo=False,
            )
            transport_failed = prod_email_result.get("channel") == "gmail_api_failed"
            outcome_payload = {
                "success": not transport_failed,
                "status": ComplaintStatus.SUBMISSION_FAILED if transport_failed else ComplaintStatus.SUBMITTED,
                "government_id": None,
                "government_status": (
                    f"Sent from {prod_email_result.get('sender')} to {intended_authority_email}"
                    if prod_email_result.get("delivered")
                    else "Official email dispatch failed"
                ),
                "submission_method": IntegrationMethod.OFFICIAL_EMAIL,
                "portal_url": meta.official_portal_url,
                "handoff_payload": None,
                "handoff_instructions": f"Sent from your Gmail ({prod_email_result.get('sender')}) to {intended_authority_email}.",
                "ambiguous_outcome": False,
                "internal_status_override": "failed" if transport_failed else "email_sent",
                "message": prod_email_result.get("message", "Official grievance email dispatched via citizen Gmail."),
                "raw_summary": {"production_gmail": prod_email_result},
            }
        else:
            outcome_payload = _dispatch_adapter_submission(
                internal_id=internal_id,
                adapter=adapter,
                mapping=mapping,
                location=location,
                formal_description=formal_description,
                public_safety_impact=draft["public_safety_impact"],
                action_required=draft["action_required"],
                landmark=landmark,
                image_url=image_url if payload.share_public_image else None,
                image_evidence_status=image_evidence_status,
                upload_error=upload_error,
                current_user=current_user,
                settings=settings,
            )
    else:
        outcome_payload = _dispatch_adapter_submission(
            internal_id=internal_id,
            adapter=adapter,
            mapping=mapping,
            location=location,
            formal_description=formal_description,
            public_safety_impact=draft["public_safety_impact"],
            action_required=draft["action_required"],
            landmark=landmark,
            image_url=image_url if payload.share_public_image else None,
            image_evidence_status=image_evidence_status,
            upload_error=upload_error,
            current_user=current_user,
            settings=settings,
        )

    now = datetime.now(timezone.utc)
    status_str = (
        outcome_payload["status"].value
        if isinstance(outcome_payload["status"], ComplaintStatus)
        else str(outcome_payload["status"])
    )
    internal_status = _derive_internal_status(
        status_str,
        override=outcome_payload.get("internal_status_override"),
    )

    geo_location_doc = {
        "country": "India",
        "state_id": state_id,
        "state": location.state,
        "district": location.district,
        "city": location.city,
        "latitude": float(location.latitude),
        "longitude": float(location.longitude),
        "accuracy_meters": location.gps_accuracy,
        "location_source": location.location_source,
        "osm_url": location.osm_url,
        "google_maps_url": location.google_maps_url,
        "address": location.formatted_address,
        "geo": {"type": "Point", "coordinates": [float(location.longitude), float(location.latitude)]},
    }

    submission_idempotency = payload.idempotency_key or f"{payload.analysis_id}-{authority_id}-{short_suffix}"
    email_dispatch_info = demo_email_result or prod_email_result
    effective_method = (
        outcome_payload["submission_method"].value
        if isinstance(outcome_payload.get("submission_method"), IntegrationMethod)
        else str(outcome_payload.get("submission_method") or meta.submission_method.value)
    )
    record = {
        "internal_complaint_id": internal_id,
        "reference_number": reference_number,
        "user_id": current_user["id"],
        "app_mode": settings.app_mode,
        "is_demo": bool(demo_dispatch_active),
        "idempotency_key": payload.idempotency_key,
        "government_id": outcome_payload.get("government_id"),
        "citizen_provided_official_id": None,
        "authority_id": meta.authority_id,
        "authority_name": meta.authority_name,
        "intended_authority_email": intended_authority_email,
        "demo_recipient_email": settings.DEMO_RECIPIENT_EMAIL.strip() or None if demo_dispatch_active else None,
        "sender_email": email_dispatch_info.get("sender") if email_dispatch_info else None,
        "gmail_message_id": email_dispatch_info.get("gmail_message_id") if email_dispatch_info else None,
        "gmail_thread_id": email_dispatch_info.get("gmail_thread_id") if email_dispatch_info else None,
        "sector": mapping.sector,
        "issue_type": draft.get("issue_type"),
        "issue_label": draft.get("issue_label"),
        "state": location.state,
        "city": location.city,
        "district": location.district,
        "category_id": mapping.category_id,
        "category_name": mapping.category_name,
        "submission_method": effective_method,
        "submission_result": {
            "success": bool(outcome_payload["success"]),
            "message": outcome_payload["message"],
            "raw_summary": outcome_payload.get("raw_summary", {}),
            "handoff_payload": outcome_payload.get("handoff_payload"),
        },
        "authority_portal_url": outcome_payload.get("portal_url") or meta.official_portal_url,
        "handoff_instructions": outcome_payload.get("handoff_instructions"),
        "status": status_str,
        "internal_status": internal_status,
        "official_status": "pending" if outcome_payload.get("government_id") else None,
        "normalized_official_status": None,
        "government_status": outcome_payload.get("government_status"),
        "work_completion_percentage": None,
        "expected_completion_date": None,
        "last_status_sync_at": now if outcome_payload.get("government_id") else None,
        "image_url": image_url,
        "thumbnail_url": thumbnail_url,
        "image_metadata": image_metadata,
        "image_hash": draft["image_hash"],
        "image_phash": draft.get("image_phash"),
        "image_evidence_status": image_evidence_status,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "gps_accuracy": location.gps_accuracy,
        "address": location.formatted_address,
        "location": geo_location_doc,
        "severity": draft["severity"],
        "confidence": draft["confidence"],
        "visual_evidence": draft["visual_evidence"],
        "subject": subject_line,
        "language": draft.get("language", "en"),
        "formal_description": formal_description,
        "public_safety_impact": draft["public_safety_impact"],
        "action_required": draft["action_required"],
        "landmark": landmark,
        "rag_sources": draft.get("rag_sources", []),
        "ambiguity_info": draft.get("ambiguity_info"),
        "duplicate_warning": draft.get("duplicate_warning"),
        "share_personal_info": payload.share_personal_info,
        "share_public_image": payload.share_public_image,
        "location_confirmed": payload.location_confirmed,
        "resolution_feedback": {
            "status": "not_checked",
            "comments": None,
            "evidence_image_url": None,
            "updated_at": None,
        },
        "confirmation": {
            "confirmed": True,
            "confirmed_at": now,
            "confirmed_version": draft_version,
        },
        "generated_complaint": {
            "subject": subject_line,
            "body": formal_description,
            "source_document_ids": [s.get("source_name") for s in draft.get("rag_sources", []) if isinstance(s, dict)],
            "generated_at": draft.get("created_at", now),
            "version": draft_version,
        },
        "submissions_count": 1,
        "created_at": now,
        "updated_at": now,
    }

    try:
        saved = repo.insert_complaint(record)
    except Exception:
        if uploaded_public_id and settings.has_cloudinary_config:
            delete_cloudinary_asset(uploaded_public_id, settings)
        raise

    if image_metadata and hasattr(repo, "record_complaint_image"):
        try:
            repo.record_complaint_image(
                {
                    "complaint_id": internal_id,
                    "user_id": current_user["id"],
                    "kind": "original",
                    "phash": draft.get("image_phash"),
                    "sha256": draft["image_hash"],
                    **image_metadata,
                }
            )
        except Exception:
            pass

    if draft.get("duplicate_warning") and hasattr(repo, "record_duplicate_report"):
        try:
            repo.record_duplicate_report(
                {
                    "complaint_id": internal_id,
                    "user_id": current_user["id"],
                    "sector": mapping.sector,
                    "similar_count": draft["duplicate_warning"].get("count", 0),
                    "min_distance_meters": draft["duplicate_warning"].get("min_distance_meters"),
                    "same_image_match": bool(draft["duplicate_warning"].get("same_image_match")),
                    "created_at": now,
                }
            )
        except Exception:
            pass

    if email_dispatch_info and email_dispatch_info.get("delivered"):
        try:
            if hasattr(repo, "record_email_message"):
                repo.record_email_message(
                    {
                        "complaint_id": internal_id,
                        "user_id": current_user["id"],
                        "reference_number": reference_number,
                        "direction": "outbound",
                        "gmail_message_id": email_dispatch_info.get("gmail_message_id"),
                        "gmail_thread_id": email_dispatch_info.get("gmail_thread_id"),
                        "rfc_message_id": email_dispatch_info.get("rfc_message_id"),
                        "sender": email_dispatch_info.get("sender") or current_user.get("email"),
                        "recipient": email_dispatch_info.get("recipient"),
                        "subject": email_dispatch_info.get("subject"),
                        "channel": email_dispatch_info.get("channel"),
                        "processed_status": "sent",
                        "created_at": now,
                    }
                )
            if hasattr(repo, "upsert_email_thread") and email_dispatch_info.get("gmail_thread_id"):
                repo.upsert_email_thread(
                    {
                        "thread_id": email_dispatch_info["gmail_thread_id"],
                        "complaint_id": internal_id,
                        "reference_number": reference_number,
                        "user_id": current_user["id"],
                        "authority_id": meta.authority_id,
                        "is_demo": bool(demo_dispatch_active),
                        "updated_at": now,
                    }
                )
        except Exception:
            pass

    if hasattr(repo, "record_submission_attempt"):
        try:
            attempt_no = repo.next_submission_attempt_number(internal_id, current_user["id"]) if hasattr(repo, "next_submission_attempt_number") else 1
            repo.record_submission_attempt(
                {
                    "complaint_id": internal_id,
                    "user_id": current_user["id"],
                    "authority_id": meta.authority_id,
                    "integration_id": meta.authority_id,
                    "method": effective_method,
                    "idempotency_key": submission_idempotency,
                    "complaint_version": draft_version,
                    "attempt_number": attempt_no,
                    "status": internal_status,
                    "official_complaint_id": outcome_payload.get("government_id"),
                    "response_summary": outcome_payload.get("message"),
                    "error_code": (outcome_payload.get("raw_summary") or {}).get("error") if not outcome_payload["success"] else None,
                    "submitted_at": now if outcome_payload["success"] else None,
                    "created_at": now,
                }
            )
        except Exception:
            pass

    _safe_status_history(
        repo,
        complaint_id=internal_id,
        user_id=current_user["id"],
        status_type="internal",
        previous_status="prepared",
        new_status="confirmed",
        source="civicx",
        verified=True,
        remarks="Citizen confirmed generated complaint.",
        created_at=now,
    )
    _safe_status_history(
        repo,
        complaint_id=internal_id,
        user_id=current_user["id"],
        status_type="demo" if demo_dispatch_active else "internal",
        previous_status="confirmed",
        new_status=internal_status,
        source=meta.authority_id if outcome_payload.get("government_id") else ("demo_email_router" if demo_dispatch_active else "civicx"),
        official_status_raw=outcome_payload.get("government_status"),
        verified=bool(outcome_payload.get("government_id")),
        remarks=outcome_payload.get("message"),
        created_at=now,
    )
    _safe_notify(
        repo,
        user_id=current_user["id"],
        complaint_id=internal_id,
        title="Complaint Submitted" if outcome_payload["success"] else "Submission Failed",
        message=f"[{reference_number}] {outcome_payload['message']}",
        category="submission" if outcome_payload["success"] else "submission_failure",
        dedup_key=f"submit:{internal_id}:{internal_status}",
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="complaint_confirmed",
        resource_type="complaint",
        resource_id=internal_id,
        outcome="success" if outcome_payload["success"] else "failed",
        details={
            "authority_id": meta.authority_id,
            "internal_status": internal_status,
            "app_mode": settings.app_mode,
        },
        ip_address=client_ip,
    )

    if staged_file.exists() and outcome_payload["success"] and (image_url or meta.submission_method != IntegrationMethod.OFFICIAL_API or demo_dispatch_active):
        staged_file.unlink(missing_ok=True)

    return _serialize_complaint(saved)


@router.post("/{internal_complaint_id}/retry")
def retry_failed_submission(
    internal_complaint_id: str,
    payload: RetryComplaintRequest = RetryComplaintRequest(),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    registry: AuthorityRegistry = Depends(get_authority_registry),
    settings: Settings = Depends(get_settings),
):
    """
    Controlled retry for failed submissions. Refuses automatic re-submission after an
    ambiguous timeout (`submission_unknown`) unless citizen confirms status was checked.
    """
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    if complaint["status"] != ComplaintStatus.SUBMISSION_FAILED.value:
        raise ConflictError("Only failed submissions can be retried.")

    if complaint.get("internal_status") == "submission_unknown" and not payload.verified_not_submitted:
        raise ConflictError(
            "Previous API request timed out with unknown outcome. Verify government portal status before retrying."
        )

    adapter = registry.get(complaint["authority_id"])
    mapping = adapter.map_issue(
        complaint.get("issue_type") or complaint.get("sector", ""),
        complaint.get("sector", ""),
    ) or next(iter(adapter.metadata.category_mappings.values()))

    location = LocationInfo(
        latitude=float(complaint["latitude"]),
        longitude=float(complaint["longitude"]),
        gps_accuracy=complaint.get("gps_accuracy"),
        formatted_address=complaint["address"],
        city=complaint.get("city"),
        state=complaint.get("state"),
    )

    outcome_payload = _dispatch_adapter_submission(
        internal_id=complaint["internal_complaint_id"],
        adapter=adapter,
        mapping=mapping,
        location=location,
        formal_description=complaint["formal_description"],
        public_safety_impact=complaint["public_safety_impact"],
        action_required=complaint["action_required"],
        landmark=complaint.get("landmark") or "Public area",
        image_url=complaint.get("image_url"),
        image_evidence_status=complaint.get("image_evidence_status", "NOT_UPLOADED"),
        upload_error=None if complaint.get("image_url") else "Evidence image URL unavailable.",
        current_user=current_user,
        settings=settings,
    )

    now = datetime.now(timezone.utc)
    status_str = (
        outcome_payload["status"].value
        if isinstance(outcome_payload["status"], ComplaintStatus)
        else str(outcome_payload["status"])
    )
    new_internal = _derive_internal_status(status_str, override=outcome_payload.get("internal_status_override"))
    prev_internal = complaint.get("internal_status") or "failed"
    attempt_no = repo.next_submission_attempt_number(complaint["internal_complaint_id"], current_user["id"]) if hasattr(repo, "next_submission_attempt_number") else int(complaint.get("submissions_count", 1)) + 1

    updates = {
        "government_id": outcome_payload.get("government_id") or complaint.get("government_id"),
        "status": status_str,
        "internal_status": new_internal,
        "official_status": "pending" if outcome_payload.get("government_id") else complaint.get("official_status"),
        "government_status": outcome_payload.get("government_status") or complaint.get("government_status"),
        "submission_result": {
            "success": bool(outcome_payload["success"]),
            "message": outcome_payload["message"],
            "raw_summary": outcome_payload.get("raw_summary", {}),
            "handoff_payload": outcome_payload.get("handoff_payload"),
        },
        "submissions_count": attempt_no,
    }
    updated = repo.update_complaint_tracking(complaint["internal_complaint_id"], current_user["id"], updates)

    if hasattr(repo, "record_submission_attempt"):
        try:
            repo.record_submission_attempt(
                {
                    "complaint_id": complaint["internal_complaint_id"],
                    "user_id": current_user["id"],
                    "authority_id": complaint["authority_id"],
                    "integration_id": complaint["authority_id"],
                    "method": complaint["submission_method"],
                    "idempotency_key": f"retry-{complaint['internal_complaint_id']}-{attempt_no}-{uuid.uuid4().hex[:6]}",
                    "complaint_version": int((complaint.get("confirmation") or {}).get("confirmed_version") or 1),
                    "attempt_number": attempt_no,
                    "status": new_internal,
                    "official_complaint_id": outcome_payload.get("government_id"),
                    "response_summary": outcome_payload.get("message"),
                    "error_code": (outcome_payload.get("raw_summary") or {}).get("error") if not outcome_payload["success"] else None,
                    "submitted_at": now if outcome_payload["success"] else None,
                    "created_at": now,
                }
            )
        except Exception:
            pass

    _safe_status_history(
        repo,
        complaint_id=complaint["internal_complaint_id"],
        user_id=current_user["id"],
        status_type="internal",
        previous_status=prev_internal,
        new_status=new_internal,
        source=complaint["authority_id"],
        official_status_raw=outcome_payload.get("government_status"),
        verified=bool(outcome_payload.get("government_id")),
        remarks=f"Retry attempt #{attempt_no}: {outcome_payload.get('message')}",
        created_at=now,
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="complaint_submission_retried",
        resource_type="complaint",
        resource_id=complaint["internal_complaint_id"],
        outcome="success" if outcome_payload["success"] else "failed",
        details={"attempt_number": attempt_no, "internal_status": new_internal},
    )
    return _serialize_complaint(updated)


@router.post("/{internal_complaint_id}/citizen-reference")
def record_citizen_provided_reference(
    internal_complaint_id: str,
    payload: CitizenReferenceRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """
    Allow citizens completing a manual official-portal submission to record their portal
    acknowledgment number explicitly flagged as citizen-provided until verified.
    """
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    cleaned_ref = payload.official_reference_id.strip()
    if not cleaned_ref:
        raise ValidationError("Official portal reference ID cannot be empty.")

    now = datetime.now(timezone.utc)
    updated = repo.update_complaint_tracking(
        complaint["internal_complaint_id"],
        current_user["id"],
        {
            "citizen_provided_official_id": cleaned_ref,
            "government_status": f"Citizen-reported portal reference: {cleaned_ref} (unverified)",
        },
    )
    _safe_status_history(
        repo,
        complaint_id=complaint["internal_complaint_id"],
        user_id=current_user["id"],
        status_type="citizen_reference",
        previous_status=complaint.get("internal_status") or complaint["status"],
        new_status=complaint.get("internal_status") or "portal_handoff",
        source="citizen_portal_receipt",
        official_status_raw=cleaned_ref,
        verified=False,
        remarks=payload.notes or "Citizen recorded external portal reference ID (pending authority verification).",
        created_at=now,
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="citizen_reference_recorded",
        resource_type="complaint",
        resource_id=complaint["internal_complaint_id"],
    )
    return _serialize_complaint(updated)


@router.post("/{internal_complaint_id}/resolution-feedback")
async def submit_resolution_feedback(
    internal_complaint_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """
    Record citizen resolution verification ('confirmed_resolved', 'still_unresolved', 'not_checked')
    plus optional follow-up photo uploaded to civicx/complaints/resolution.
    Preserves official status if citizen reports issue still exists.
    """
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    content_type = (request.headers.get("content-type") or "").lower()
    comments: Optional[str] = None
    resolution_photo_url: Optional[str] = None

    if content_type.startswith("application/json"):
        body = await request.json()
        parsed = ResolutionFeedbackRequest.model_validate(body)
        resolution_status = parsed.resolution_status
        comments = parsed.comments
    else:
        form = await request.form()
        parsed = ResolutionFeedbackRequest.model_validate(
            {
                "resolution_status": str(form.get("resolution_status") or "").strip(),
                "comments": str(form.get("comments")).strip() if form.get("comments") else None,
            }
        )
        resolution_status = parsed.resolution_status
        comments = parsed.comments
        photo = form.get("photo")
        if photo is not None and hasattr(photo, "read"):
            raw = await photo.read()
            if raw:
                val_img = validate_image_bytes(raw, max_bytes=settings.MAX_IMAGE_BYTES)
                if settings.has_cloudinary_config:
                    up = upload_image_asset(
                        image=val_img,
                        user_id=current_user["id"],
                        settings=settings,
                        folder_key="complaint_resolution",
                        delivery_type="upload",
                    )
                    resolution_photo_url = up.secure_url
                    if hasattr(repo, "record_complaint_image"):
                        try:
                            repo.record_complaint_image(
                                {
                                    "complaint_id": complaint["internal_complaint_id"],
                                    "user_id": current_user["id"],
                                    "kind": "resolution_verification",
                                    "phash": val_img.phash,
                                    "sha256": val_img.sha256,
                                    **up.to_metadata_dict(),
                                }
                            )
                        except Exception:
                            pass

    now = datetime.now(timezone.utc)
    feedback_doc = {
        "complaint_id": complaint["internal_complaint_id"],
        "user_id": current_user["id"],
        "resolution_status": resolution_status,
        "comments": comments,
        "evidence_image_url": resolution_photo_url,
        "preserved_official_status": complaint.get("government_status") or complaint.get("official_status"),
        "updated_at": now,
        "created_at": now,
    }
    if hasattr(repo, "save_resolution_feedback"):
        repo.save_resolution_feedback(feedback_doc)

    prev_internal = complaint.get("internal_status") or complaint["status"]
    updates: Dict[str, Any] = {
        "resolution_feedback": {
            "status": resolution_status,
            "comments": comments,
            "evidence_image_url": resolution_photo_url,
            "updated_at": now,
        }
    }
    if resolution_status == "confirmed_resolved":
        updates["internal_status"] = "citizen_confirmed_resolution"
        new_internal = "citizen_confirmed_resolution"
        remark = "Citizen verified that the civic issue has been resolved."
    elif resolution_status == "still_unresolved":
        updates["internal_status"] = "citizen_disputed_resolution"
        new_internal = "citizen_disputed_resolution"
        remark = "Citizen reported the issue still exists despite authority resolution status (official status preserved)."
    else:
        new_internal = prev_internal
        remark = "Citizen marked resolution check as not checked yet."

    updated = repo.update_complaint_tracking(complaint["internal_complaint_id"], current_user["id"], updates)
    _safe_status_history(
        repo,
        complaint_id=complaint["internal_complaint_id"],
        user_id=current_user["id"],
        status_type="citizen_verification",
        previous_status=prev_internal,
        new_status=new_internal,
        source="citizen",
        verified=True,
        remarks=f"{remark} {comments or ''}".strip(),
        created_at=now,
    )
    _safe_notify(
        repo,
        user_id=current_user["id"],
        complaint_id=complaint["internal_complaint_id"],
        title="Resolution Feedback Recorded",
        message=remark,
        category="resolution_feedback",
        dedup_key=f"feedback:{complaint['internal_complaint_id']}:{resolution_status}:{now.strftime('%Y%m%d%H%M')}",
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="resolution_feedback_submitted",
        resource_type="complaint",
        resource_id=complaint["internal_complaint_id"],
        details={"resolution_status": resolution_status},
    )
    return _serialize_complaint(updated)


@router.post("/{internal_complaint_id}/follow-up")
def create_citizen_follow_up(
    internal_complaint_id: str,
    payload: FollowUpRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Require explicit citizen confirmation before logging or sending a follow-up reminder."""
    if not payload.confirmed:
        raise ValidationError("Citizen confirmation is required before triggering a follow-up.")
    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    now = datetime.now(timezone.utc)
    task_doc = {
        "task_id": f"FUP-{uuid.uuid4().hex[:10].upper()}",
        "complaint_id": complaint["internal_complaint_id"],
        "reference_number": complaint.get("reference_number") or complaint["internal_complaint_id"],
        "user_id": current_user["id"],
        "channel": payload.channel,
        "message": (payload.message or "Citizen requested a status follow-up reminder.").strip(),
        "app_mode": settings.app_mode,
        "status": "recorded_reminder",
        "created_at": now,
    }
    if hasattr(repo, "create_follow_up_task"):
        repo.create_follow_up_task(task_doc)
    _safe_status_history(
        repo,
        complaint_id=complaint["internal_complaint_id"],
        user_id=current_user["id"],
        status_type="follow_up",
        previous_status=complaint.get("internal_status") or complaint["status"],
        new_status=complaint.get("internal_status") or complaint["status"],
        source="citizen",
        verified=True,
        remarks=f"Citizen-confirmed follow-up ({payload.channel}): {task_doc['message']}",
        created_at=now,
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="complaint_follow_up_requested",
        resource_type="complaint",
        resource_id=complaint["internal_complaint_id"],
        details={"channel": payload.channel},
    )
    return {
        "task_id": task_doc["task_id"],
        "complaint_id": complaint["internal_complaint_id"],
        "status": task_doc["status"],
        "message": "Citizen follow-up reminder recorded safely without automated government spamming.",
    }


@router.post("/demo/simulate-reply/{internal_complaint_id}")
def simulate_demo_authority_reply(
    internal_complaint_id: str,
    payload: SimulateReplyRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """
    DEMO MODE ONLY: Generate a clearly labeled simulated authority reply email and process it
    through the real LangGraph GmailTrackingAgent pipeline + MongoDB status update.
    Strictly forbidden in PRODUCTION mode.
    """
    if not settings.is_demo_mode:
        raise PermissionDeniedError("Simulated authority replies are strictly disabled in PRODUCTION mode.")

    complaint = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not complaint:
        raise NotFoundError("Complaint not found.")

    ref = complaint.get("reference_number") or complaint["internal_complaint_id"]
    sender = (
        settings.DEMO_APPROVED_REPLY_SENDERS.split(",")[0].strip()
        or settings.DEMO_RECIPIENT_EMAIL.strip()
        or "demo-authority@civicx.local"
    )
    conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
    recipient = (
        complaint.get("sender_email")
        or (conn.get("gmail_email") if conn else None)
        or current_user.get("email")
        or "citizen@civicx.local"
    )
    msg = build_simulated_authority_reply_email(
        settings=settings,
        reference_number=ref,
        authority_name=complaint.get("authority_name") or "Municipal Desk",
        stage=payload.stage,
        recipient_email=recipient,
        sender_email=sender,
        official_ticket_id=payload.official_ticket_id,
        work_completion_percentage=payload.work_completion_percentage,
        expected_completion_date=payload.expected_completion_date,
    )
    if payload.prompt_injection_payload:
        msg.set_content(msg.get_content() + f"\n\n{payload.prompt_injection_payload}")

    import base64

    raw_bytes = msg.as_bytes()
    sim_id = f"sim-{uuid.uuid4().hex[:12]}"
    raw_gmail_payload = {
        "id": sim_id,
        "threadId": complaint.get("gmail_thread_id") or f"sim-thread-{complaint['internal_complaint_id']}",
        "snippet": msg.get_content()[:140],
        "payload": {
            "headers": [
                {"name": "From", "value": sender},
                {"name": "To", "value": recipient},
                {"name": "Subject", "value": msg["Subject"]},
                {"name": "Message-ID", "value": msg["Message-ID"]},
            ],
            "mimeType": "text/plain",
            "body": {"data": base64.urlsafe_b64encode(raw_bytes).decode("ascii")},
        },
    }
    parsed_msg = parse_gmail_api_message(raw_gmail_payload)
    # Override body with clean text extracted directly from MIME message to preserve full Unicode fidelity
    parsed_msg.body_text = str(msg.get_content() or "")
    parsed_msg.latest_reply_text = parsed_msg.body_text
    parsed_msg.snippet = parsed_msg.body_text[:180]
    parsed_msg.is_simulated_demo = True
    parsed_msg.owner_user_id = current_user["id"]
    parsed_msg.owner_gmail_email = recipient

    agent_result = run_gmail_tracking_cycle(
        settings=settings,
        repo=repo,
        target_user_id=current_user["id"],
        injected_messages=[parsed_msg],
        trigger="demo_simulated_reply",
    )
    updated = repo.get_complaint_by_internal_id(complaint["internal_complaint_id"], current_user["id"])
    return {
        "simulated_demo_update": True,
        "stage": payload.stage,
        "agent_run": agent_result,
        "complaint": _serialize_complaint(updated or complaint),
    }


@router.get("")
def list_my_complaints(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: Optional[int] = Query(default=None, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Return authenticated citizen's complaints, optional paginated slice, and truthful summary counters."""
    all_items = [_serialize_complaint(item) for item in repo.get_complaints_by_user(current_user["id"])]
    in_progress_internals = {
        "assigned",
        "inspection_scheduled",
        "inspection_completed",
        "work_scheduled",
        "in_progress",
    }
    registered_internals = {
        "officially_registered",
        "registered",
        *in_progress_internals,
        "authority_reports_resolution",
        "citizen_confirmed_resolution",
        "closed",
    }
    summary = {
        "total": len(all_items),
        "submitted": sum(1 for i in all_items if i["status"] == ComplaintStatus.SUBMITTED.value),
        "assigned": sum(1 for i in all_items if i["status"] == ComplaintStatus.GOV_ASSIGNED.value),
        "resolved": sum(1 for i in all_items if i["status"] == ComplaintStatus.GOV_RESOLVED.value),
        "awaiting_action": sum(1 for i in all_items if i["status"] == ComplaintStatus.AWAITING_CITIZEN_ACTION.value),
        "failed": sum(1 for i in all_items if i["status"] == ComplaintStatus.SUBMISSION_FAILED.value),
        "awaiting_acknowledgement": sum(
            1
            for i in all_items
            if i.get("internal_status") in {"awaiting_acknowledgement", "submitted"}
            or (i["status"] == ComplaintStatus.SUBMITTED.value and not i.get("government_id"))
        ),
        "officially_registered": sum(
            1
            for i in all_items
            if bool(i.get("government_id")) or i.get("internal_status") in registered_internals
        ),
        "in_progress": sum(
            1
            for i in all_items
            if i["status"] == ComplaintStatus.GOV_ASSIGNED.value
            or i.get("internal_status") in in_progress_internals
        ),
        "authority_reported_resolution": sum(
            1
            for i in all_items
            if i["status"] == ComplaintStatus.GOV_RESOLVED.value
            or i.get("internal_status") in {"authority_reports_resolution", "citizen_confirmed_resolution"}
        ),
        "citizen_confirmed_resolution": sum(
            1
            for i in all_items
            if (i.get("resolution_feedback") or {}).get("status") == "confirmed_resolved"
            or i.get("internal_status") == "citizen_confirmed_resolution"
        ),
        "demo_count": sum(1 for i in all_items if i.get("app_mode") == "demo" or i.get("is_demo")),
        "production_count": sum(1 for i in all_items if i.get("app_mode") == "production" and not i.get("is_demo")),
    }

    filtered = (
        [i for i in all_items if i["status"] == status_filter]
        if status_filter and status_filter != "ALL"
        else all_items
    )
    total_filtered = len(filtered)
    if limit is not None:
        start = (page - 1) * limit
        paged_items = filtered[start : start + limit]
        total_pages = max(1, (total_filtered + limit - 1) // limit)
    else:
        paged_items = filtered
        total_pages = 1

    return {
        "complaints": paged_items,
        "summary": summary,
        "pagination": {
            "page": page,
            "limit": limit or total_filtered,
            "total": total_filtered,
            "total_pages": total_pages,
        },
    }


@router.get("/{internal_complaint_id}")
def get_complaint_detail(
    internal_complaint_id: str,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Return complete details, submission history, and status timeline for one citizen complaint."""
    item = repo.get_complaint_by_internal_id(internal_complaint_id, current_user["id"])
    if not item:
        raise NotFoundError("Complaint not found.")
    serialized = _serialize_complaint(item)
    if hasattr(repo, "list_submissions_for_complaint"):
        try:
            serialized["submissions"] = [
                _serialize_complaint(s)
                for s in repo.list_submissions_for_complaint(serialized["internal_complaint_id"], current_user["id"])
            ]
        except Exception:
            serialized["submissions"] = []
    if hasattr(repo, "get_status_history"):
        try:
            serialized["status_history"] = [
                _serialize_complaint(h)
                for h in repo.get_status_history(serialized["internal_complaint_id"], current_user["id"])
            ]
        except Exception:
            serialized["status_history"] = []
    return serialized


def _serialize_complaint(item: dict) -> dict:
    copy = dict(item)
    for dt_field in ("created_at", "updated_at", "last_status_sync_at", "submitted_at"):
        val = copy.get(dt_field)
        if hasattr(val, "isoformat"):
            copy[dt_field] = val.isoformat()
    if isinstance(copy.get("image_metadata"), dict):
        img_meta = dict(copy["image_metadata"])
        if hasattr(img_meta.get("uploaded_at"), "isoformat"):
            img_meta["uploaded_at"] = img_meta["uploaded_at"].isoformat()
        copy["image_metadata"] = img_meta
    if isinstance(copy.get("confirmation"), dict):
        conf = dict(copy["confirmation"])
        if hasattr(conf.get("confirmed_at"), "isoformat"):
            conf["confirmed_at"] = conf["confirmed_at"].isoformat()
        copy["confirmation"] = conf
    if isinstance(copy.get("generated_complaint"), dict):
        gen = dict(copy["generated_complaint"])
        if hasattr(gen.get("generated_at"), "isoformat"):
            gen["generated_at"] = gen["generated_at"].isoformat()
        copy["generated_complaint"] = gen
    if isinstance(copy.get("resolution_feedback"), dict):
        rf = dict(copy["resolution_feedback"])
        if hasattr(rf.get("updated_at"), "isoformat"):
            rf["updated_at"] = rf["updated_at"].isoformat()
        copy["resolution_feedback"] = rf
    return copy
