from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.database.models import ComplaintStatus, LocationInfo


class IntegrationMethod(str, Enum):
    OFFICIAL_API = "official_api"
    AUTHORIZED_PARTNER = "authorized_partner"
    OFFICIAL_PORTAL_HANDOFF = "official_portal_handoff"
    OFFICIAL_EMAIL = "official_email"
    MANUAL_SUBMISSION_ASSISTANCE = "manual_submission_assistance"


class ImageRequirements(BaseModel):
    required: bool = True
    requires_public_url: bool = False
    allowed_mime_types: List[str] = Field(default_factory=lambda: ["image/jpeg", "image/png", "image/webp"])
    max_size_mb: float = 10.0


class GpsRequirements(BaseModel):
    required: bool = True
    requires_reverse_geocoded_address: bool = True


class AuthRequirements(BaseModel):
    auth_type: str
    env_vars: List[str] = Field(default_factory=list)
    notes: str = ""


class CategoryMapping(BaseModel):
    category_id: str
    category_name: str
    sector: str


class AuthorityMetadata(BaseModel):
    authority_id: str
    authority_name: str
    level: str  # "municipal" | "state" | "national"
    states: List[str] = Field(default_factory=lambda: ["ALL"])
    cities: List[str] = Field(default_factory=lambda: ["ALL"])
    supported_sectors: List[str]
    category_mappings: Dict[str, CategoryMapping] = Field(default_factory=dict)
    sector_fallbacks: Dict[str, CategoryMapping] = Field(default_factory=dict)
    required_fields: List[str] = Field(default_factory=list)
    image_requirements: ImageRequirements = Field(default_factory=ImageRequirements)
    gps_requirements: GpsRequirements = Field(default_factory=GpsRequirements)
    auth_requirements: AuthRequirements
    submission_method: IntegrationMethod
    supports_status_retrieval: bool = False
    official_documentation_ref: str
    official_portal_url: str
    priority: int = 50
    description: str = ""


class ResolvedAuthorityCandidate(BaseModel):
    authority_id: str
    authority_name: str
    level: str
    submission_method: IntegrationMethod
    supports_status_retrieval: bool
    configured: bool
    category_id: str
    category_name: str
    sector: str
    official_portal_url: str
    official_documentation_ref: str
    required_fields: List[str]
    image_requirements: ImageRequirements
    gps_requirements: GpsRequirements
    auth_requirements: AuthRequirements
    score: int
    match_reason: str


class ClarificationOption(BaseModel):
    field: str
    label: str
    options: List[Dict[str, str]] = Field(default_factory=list)


class AuthorityResolutionResult(BaseModel):
    primary: ResolvedAuthorityCandidate
    eligible_authorities: List[ResolvedAuthorityCandidate]
    jurisdiction_classification: str = "urban"  # "urban" | "rural" | "highway"
    road_ownership: Optional[str] = None
    is_ambiguous: bool = False
    ambiguity_reason: Optional[str] = None
    clarification_questions: List[ClarificationOption] = Field(default_factory=list)


class SubmissionContext(BaseModel):
    internal_complaint_id: str
    category_id: str
    category_name: str
    sector: str
    formal_description: str
    public_safety_impact: str
    action_required: str
    landmark: str
    location: LocationInfo
    image_url: Optional[str] = None
    user_id: str
    full_name: str
    mobile_number: str
    email: str


class SubmissionOutcome(BaseModel):
    success: bool
    status: ComplaintStatus
    government_id: Optional[str] = None
    government_status: Optional[str] = None
    submission_method: IntegrationMethod
    portal_url: Optional[str] = None
    handoff_payload: Optional[Dict[str, Any]] = None
    handoff_instructions: Optional[str] = None
    message: str
    ambiguous_outcome: bool = False
    internal_status_override: Optional[str] = None
    raw_summary: Dict[str, Any] = Field(default_factory=dict)


class StatusSyncOutcome(BaseModel):
    supported: bool
    status: ComplaintStatus
    government_status: Optional[str] = None
    official_status_raw: Optional[str] = None
    official_status_normalized: Optional[str] = None
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
