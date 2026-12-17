from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ComplaintStatus(str, Enum):
    """Canonical lifecycle statuses distinguishing internal vs government states."""

    PREPARED = "Prepared"
    SUBMITTED = "Submitted"
    SUBMISSION_FAILED = "Submission Failed"
    AWAITING_CITIZEN_ACTION = "Awaiting Citizen Action"
    GOV_STATUS_UNAVAILABLE = "Government Status Unavailable"
    GOV_ASSIGNED = "Government Assigned"
    GOV_RESOLVED = "Government Resolved"
    GOV_REJECTED = "Government Rejected"


class InternalComplaintStatus(str, Enum):
    """Granular internal CivicX workflow states separate from official portal states."""

    DRAFT = "draft"
    ANALYZING = "analyzing"
    PREPARED = "prepared"
    CONFIRMED = "citizen_confirmed"
    SUBMISSION_ATTEMPTED = "submission_attempted"
    SUBMITTED = "submitted"
    EMAIL_SENT = "email_sent"
    PORTAL_HANDOFF = "portal_handoff"
    AWAITING_ACKNOWLEDGEMENT = "awaiting_acknowledgement"
    REGISTERED = "officially_registered"
    SUBMISSION_UNKNOWN = "submission_unknown"
    FAILED = "failed"


class OfficialComplaintStatus(str, Enum):
    """Normalized official government statuses returned only by verified authority syncs or tracked replies."""

    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    REGISTERED = "officially_registered"
    ASSIGNED = "assigned"
    INSPECTION_SCHEDULED = "inspection_scheduled"
    INSPECTION_COMPLETED = "inspection_completed"
    WORK_SCHEDULED = "work_scheduled"
    IN_PROGRESS = "in_progress"
    AUTHORITY_REPORTS_RESOLUTION = "authority_reports_resolution"
    CITIZEN_CONFIRMED_RESOLUTION = "citizen_confirmed_resolution"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    ADDITIONAL_INFO_REQUIRED = "additional_information_required"
    TRANSFERRED = "transferred"
    CLOSED = "closed"


class ImageMetadataModel(BaseModel):
    """Cloudinary asset metadata stored alongside complaints without embedding large binary blobs."""

    provider: str = "cloudinary"
    asset_id: Optional[str] = None
    public_id: str
    secure_url: str
    format: str
    width: Optional[int] = None
    height: Optional[int] = None
    size_bytes: int
    access_type: str = "restricted"
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LocationInfo(BaseModel):
    """Structured geocoded location returned by reverse geocoding with explicit source provenance."""

    latitude: float
    longitude: float
    gps_accuracy: Optional[float] = None
    location_source: str = "device_gps"  # "device_gps" | "manual" | "exif_assisted"
    captured_at: Optional[datetime] = None
    formatted_address: str
    road: Optional[str] = None
    neighbourhood: Optional[str] = None
    suburb: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    state_id: Optional[str] = None
    postcode: Optional[str] = None
    country_code: Optional[str] = None
    osm_url: Optional[str] = None
    google_maps_url: Optional[str] = None
    device_latitude: Optional[float] = None
    device_longitude: Optional[float] = None
    device_accuracy: Optional[float] = None
    photo_exif_latitude: Optional[float] = None
    photo_exif_longitude: Optional[float] = None


class RagSourceReference(BaseModel):
    """Source citation retrieved from ChromaDB knowledge base."""

    authority_id: str
    source_name: str
    document_type: str
    page: Optional[int] = None
    snippet: str
    score: Optional[float] = None


class SubmissionRecordModel(BaseModel):
    """Individual dispatch attempt persisted in the `submissions` collection."""

    id: Optional[str] = None
    complaint_id: str
    user_id: str
    authority_id: str
    integration_id: str
    method: str
    idempotency_key: str
    complaint_version: int = 1
    attempt_number: int = 1
    status: str = "pending"
    official_complaint_id: Optional[str] = None
    response_summary: Optional[str] = None
    error_code: Optional[str] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatusHistoryEntryModel(BaseModel):
    """Append-only internal or official complaint status transition entry."""

    id: Optional[str] = None
    complaint_id: str
    status_type: str = "internal"
    previous_status: Optional[str] = None
    new_status: str
    source: str = "civicx"
    official_status_raw: Optional[str] = None
    verified: bool = False
    remarks: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditLogEntryModel(BaseModel):
    """Sanitized queryable audit log record stored in MongoDB `audit_logs`."""

    id: Optional[str] = None
    user_id: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    outcome: str = "success"
    details: Dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class KnowledgeDocumentModel(BaseModel):
    """Official reference document metadata stored alongside Chroma vector chunks."""

    id: Optional[str] = None
    title: str
    authority_id: str
    integration_id: str
    source_url: Optional[str] = None
    document_type: str
    state_id: Optional[str] = None
    version: str = "1.0"
    checksum: str
    chunk_count: int = 0
    verification_status: str = "verified"
    indexed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_verified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PreparedComplaintDraft(BaseModel):
    """Prepared complaint returned after AI analysis before citizen confirmation."""

    analysis_id: str
    user_id: str
    image_hash: str
    image_mime_type: str
    image_base64_preview: Optional[str] = None

    # Canonical AI issue detection (authority-independent)
    sector: str
    sector_label: str
    issue_type: str
    severity: str
    confidence: Optional[float] = None
    visual_evidence: List[str]

    # Resolved Authority & Category Mapping
    authority_id: str
    authority_name: str
    integration_method: str
    authority_portal_url: str
    category_id: str
    category_name: str
    eligible_authorities: List[Dict[str, Any]] = Field(default_factory=list)

    # Verified Location
    location: LocationInfo

    # Structured Complaint Content (Groq + RAG)
    formal_description: str
    public_safety_impact: str
    action_required: str
    suggested_landmark: str
    authority_payload_preview: Dict[str, Any] = Field(default_factory=dict)
    rag_sources: List[RagSourceReference] = Field(default_factory=list)
    rag_status: str = "not_run"

    version: int = 1
    status: ComplaintStatus = ComplaintStatus.PREPARED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ComplaintRecord(BaseModel):
    """Full persisted citizen complaint record stored in MongoDB."""

    internal_complaint_id: str
    reference_number: Optional[str] = None
    user_id: str
    idempotency_key: Optional[str] = None

    # Authority & Government tracking fields
    government_id: Optional[str] = None
    citizen_provided_official_id: Optional[str] = None
    authority_id: str
    authority_name: str
    sector: str
    state: Optional[str] = None
    city: Optional[str] = None
    category_id: str
    category_name: str
    submission_method: str
    submission_result: Dict[str, Any] = Field(default_factory=dict)
    authority_portal_url: Optional[str] = None
    handoff_instructions: Optional[str] = None

    # Status tracking
    status: ComplaintStatus
    internal_status: Optional[str] = None
    official_status: Optional[str] = None
    government_status: Optional[str] = None
    last_status_sync_at: Optional[datetime] = None

    # Evidence & Location
    image_url: Optional[str] = None
    image_metadata: Optional[ImageMetadataModel] = None
    image_hash: str
    image_evidence_status: str = "NOT_UPLOADED"
    latitude: float
    longitude: float
    gps_accuracy: Optional[float] = None
    address: str
    location: Optional[Dict[str, Any]] = None

    # Complaint details
    severity: str
    confidence: Optional[float] = None
    visual_evidence: List[str] = Field(default_factory=list)
    formal_description: str
    public_safety_impact: str
    action_required: str
    landmark: Optional[str] = None
    rag_sources: List[RagSourceReference] = Field(default_factory=list)

    confirmation: Dict[str, Any] = Field(default_factory=dict)
    generated_complaint: Dict[str, Any] = Field(default_factory=dict)
    submissions_count: int = 0

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
