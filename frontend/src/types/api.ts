export type IntegrationMethod =
  | "official_api"
  | "authorized_partner"
  | "official_portal_handoff"
  | "official_email"
  | "manual_submission_assistance";

export type ComplaintStatus =
  | "Prepared"
  | "Submitted"
  | "Submission Failed"
  | "Awaiting Citizen Action"
  | "Government Status Unavailable"
  | "Government Assigned"
  | "Government Resolved"
  | "Government Rejected";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  mobile?: string | null;
  mobile_number: string;
  mobile_verified?: boolean;
  profile_picture?: string | null;
  profile_completed?: boolean;
  is_active?: boolean;
  auth_provider?: "local" | "google" | string;
  auth_providers?: string[];
  email_verified?: boolean;
  last_login_at?: string | null;
  created_at?: string | null;
}

export interface GoogleAuthUrlResponse {
  authorization_url: string;
  configured: boolean;
}

export interface GmailAuthUrlResponse {
  authorization_url: string;
  configured: boolean;
  redirect_uri?: string;
  scopes?: string[];
}

export interface GmailConnectionStatus {
  connected: boolean;
  connection_status: "connected" | "disconnected" | "revoked" | "expired" | string;
  gmail_email?: string | null;
  granted_scopes?: string[];
  has_send_scope?: boolean;
  has_readonly_scope?: boolean;
  token_expiry?: string | null;
  connected_at?: string | null;
  last_sync_at?: string | null;
  oauth_configured?: boolean;
  is_same_as_demo_authority?: boolean;
  demo_authority_email?: string | null;
  message?: string | null;
}

export interface GoogleCallbackResponse {
  status?: "authenticated" | "requires_account_linking" | string;
  requires_linking?: boolean;
  access_token?: string | null;
  user?: UserProfile | null;
  link_token?: string | null;
  email?: string | null;
  full_name?: string | null;
  profile_picture?: string | null;
  message?: string | null;
}

export interface ForgotPasswordResponse {
  status: string;
  message: string;
}

export interface LoginHistoryEntry {
  id?: string;
  login_time: string;
  login_at?: string;
  login_method?: string;
  status?: string;
  ip_address?: string | null;
  user_agent?: string | null;
}

export interface LocationInfo {
  latitude: number;
  longitude: number;
  gps_accuracy?: number | null;
  location_source?: string;
  captured_at?: string | null;
  osm_url?: string | null;
  google_maps_url?: string | null;
  device_latitude?: number | null;
  device_longitude?: number | null;
  device_accuracy?: number | null;
  photo_exif_latitude?: number | null;
  photo_exif_longitude?: number | null;
  formatted_address: string;
  road?: string | null;
  neighbourhood?: string | null;
  suburb?: string | null;
  city?: string | null;
  district?: string | null;
  state?: string | null;
  state_id?: string | null;
  postcode?: string | null;
  country_code?: string | null;
}

export interface ClarificationOption {
  field: string;
  label: string;
  options: { value: string; label: string }[];
}

export interface AmbiguityInfo {
  is_ambiguous: boolean;
  ambiguity_reason?: string | null;
  jurisdiction_classification?: string;
  road_ownership?: string | null;
  clarification_questions: ClarificationOption[];
}

export interface DuplicateWarning {
  has_similar_nearby: boolean;
  count: number;
  min_distance_meters?: number | null;
  same_image_match: boolean;
  latest_reported_at?: string | null;
  sample_status?: string | null;
  warning_message: string;
}

export interface DemoModeInfo {
  app_mode: "demo" | "production" | string;
  is_demo_mode: boolean;
  intended_authority_name: string;
  intended_authority_email?: string | null;
  actual_demo_recipient?: string | null;
  demo_email_configured: boolean;
  citizen_gmail_connected?: boolean;
  citizen_gmail_email?: string | null;
  same_as_demo_authority?: boolean;
  notice: string;
}

export interface ResolutionFeedbackInfo {
  status: "not_checked" | "confirmed_resolved" | "still_unresolved" | string;
  comments?: string | null;
  evidence_image_url?: string | null;
  updated_at?: string | null;
}

export interface RagSourceReference {
  authority_id: string;
  source_name: string;
  document_type: string;
  page?: number | null;
  snippet: string;
  score?: number | null;
}

export interface EligibleAuthorityCandidate {
  authority_id: string;
  authority_name: string;
  level: string;
  submission_method: IntegrationMethod;
  supports_status_retrieval: boolean;
  configured: boolean;
  category_id: string;
  category_name: string;
  sector: string;
  official_portal_url: string;
  official_documentation_ref: string;
  required_fields: string[];
  score: number;
  match_reason: string;
}

export interface SubmissionRecordEntry {
  id?: string;
  complaint_id: string;
  authority_id: string;
  integration_id: string;
  method: string;
  idempotency_key: string;
  complaint_version: number;
  attempt_number: number;
  status: string;
  official_complaint_id?: string | null;
  response_summary?: string | null;
  error_code?: string | null;
  submitted_at?: string | null;
  created_at: string;
}

export interface StatusHistoryEntry {
  id?: string;
  complaint_id: string;
  status_type: string;
  previous_status?: string | null;
  new_status: string;
  source: string;
  official_status_raw?: string | null;
  verified: boolean;
  remarks?: string | null;
  created_at: string;
}

export interface AnalysisTimingsMs {
  image_ms: number;
  gps_ms: number;
  vision_ms: number;
  authority_ms: number;
  rag_ms: number;
  groq_ms: number;
  duplicate_ms: number;
  total_ms: number;
  fast_demo_mode: boolean;
}

export type AnalysisStageKey =
  | "optimizing_photo"
  | "identifying_problem"
  | "detecting_location"
  | "finding_authority"
  | "retrieving_rag"
  | "preparing_complaint"
  | "complete"
  | "error";

export interface AnalyzeProgressEvent {
  stage: AnalysisStageKey;
  status: "pending" | "in_progress" | "completed" | "failed" | string;
  ms?: number;
  data?: Record<string, unknown>;
  draft?: PreparedComplaintDraft;
  status_code?: number;
  error?: string;
  message?: string;
}

export interface PreparedComplaintDraft {
  analysis_id: string;
  user_id: string;
  app_mode?: "demo" | "production" | string;
  image_hash: string;
  image_phash?: string | null;
  image_mime_type: string;
  exif_gps_detected?: boolean;
  sector: string;
  sector_label: string;
  issue_type: string;
  issue_label: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  confidence: number | null;
  visual_evidence: string[];
  safety_concern?: string | null;
  ai_needs_more_info?: boolean;
  ai_additional_info_prompt?: string | null;
  ai_fallback_mode?: boolean;
  authority_id: string;
  authority_name: string;
  integration_method: IntegrationMethod;
  authority_portal_url: string;
  authority_configured: boolean;
  category_id: string;
  category_name: string;
  eligible_authorities: EligibleAuthorityCandidate[];
  ambiguity_info?: AmbiguityInfo | null;
  duplicate_warning?: DuplicateWarning | null;
  demo_mode_info?: DemoModeInfo | null;
  location: LocationInfo;
  subject?: string;
  language?: string;
  formal_description: string;
  public_safety_impact: string;
  action_required: string;
  suggested_landmark: string;
  timings_ms?: AnalysisTimingsMs | null;
  rag_sources: RagSourceReference[];
  rag_status: string;
  version?: number;
  status: ComplaintStatus;
  created_at: string;
}

export interface SubmissionResultDetails {
  success: boolean;
  message: string;
  raw_summary?: Record<string, unknown>;
  handoff_payload?: Record<string, unknown> | null;
}

export interface ComplaintRecord {
  id?: string;
  internal_complaint_id: string;
  reference_number?: string | null;
  user_id: string;
  app_mode?: "demo" | "production" | string;
  is_demo?: boolean;
  government_id?: string | null;
  citizen_provided_official_id?: string | null;
  authority_id: string;
  authority_name: string;
  intended_authority_email?: string | null;
  demo_recipient_email?: string | null;
  sender_email?: string | null;
  gmail_message_id?: string | null;
  gmail_thread_id?: string | null;
  sector: string;
  issue_type?: string | null;
  issue_label?: string | null;
  state?: string | null;
  city?: string | null;
  category_id: string;
  category_name: string;
  submission_method: IntegrationMethod;
  submission_result: SubmissionResultDetails;
  authority_portal_url?: string | null;
  handoff_instructions?: string | null;
  status: ComplaintStatus;
  internal_status?: string | null;
  official_status?: string | null;
  normalized_official_status?: string | null;
  government_status?: string | null;
  work_completion_percentage?: number | null;
  expected_completion_date?: string | null;
  last_status_sync_at?: string | null;
  image_url?: string | null;
  thumbnail_url?: string | null;
  image_hash: string;
  image_phash?: string | null;
  image_evidence_status: string;
  latitude: number;
  longitude: number;
  gps_accuracy?: number | null;
  address: string;
  location?: Partial<LocationInfo> & { geo?: unknown };
  severity: string;
  confidence: number | null;
  visual_evidence: string[];
  subject?: string | null;
  language?: string | null;
  formal_description: string;
  public_safety_impact: string;
  action_required: string;
  landmark?: string | null;
  rag_sources: RagSourceReference[];
  ambiguity_info?: AmbiguityInfo | null;
  duplicate_warning?: DuplicateWarning | null;
  share_personal_info?: boolean;
  share_public_image?: boolean;
  resolution_feedback?: ResolutionFeedbackInfo | null;
  submissions?: SubmissionRecordEntry[];
  status_history?: StatusHistoryEntry[];
  submissions_count?: number;
  created_at: string;
  updated_at: string;
}

export interface PaginationInfo {
  page: number;
  limit: number;
  total: number;
  total_pages: number;
}

export interface ComplaintsSummary {
  total: number;
  submitted: number;
  assigned: number;
  resolved: number;
  awaiting_action: number;
  failed: number;
  awaiting_acknowledgement?: number;
  officially_registered?: number;
  in_progress?: number;
  authority_reported_resolution?: number;
  citizen_confirmed_resolution?: number;
  demo_count?: number;
  production_count?: number;
}

export interface AuthorityMetadataSummary {
  authority_id: string;
  authority_name: string;
  level: string;
  states: string[];
  cities: string[];
  supported_sectors: string[];
  submission_method: IntegrationMethod;
  supports_status_retrieval: boolean;
  official_portal_url: string;
  configured: boolean;
  description: string;
}

export interface SectorSummary {
  id: string;
  label: string;
  description: string;
}

export interface CanonicalIssueSummary {
  id: string;
  sector: string;
  label: string;
  description: string;
}

export interface IndianStateRecord {
  id: string;
  name: string;
  code?: string;
  type?: string;
}

export interface IndianCityRecord {
  id: string;
  name: string;
  state_id: string;
  state_name?: string;
  tier?: string;
}

export interface AuthorityIntegrationItem {
  id: string;
  name: string;
  adapter_key: string;
  submission_method: IntegrationMethod;
  supports_image: boolean;
  supports_gps: boolean;
  supports_tracking: boolean;
  access_status: "authorized" | "approval_required" | "portal_only" | "email_accepted" | "disabled" | "documented" | string;
  enabled: boolean;
  portal_url: string;
  documentation_ref: string;
  credential_env_vars?: string[];
}

export interface UpdateDraftPayload {
  formal_description?: string;
  suggested_landmark?: string;
  city?: string;
  district?: string;
  state?: string;
  formatted_address?: string;
  latitude?: number;
  longitude?: number;
  location_source?: string;
  road_ownership?: string;
  language?: string;
}

export interface EmailUpdateMessage {
  id?: string;
  gmail_message_id?: string | null;
  sender?: string | null;
  subject?: string | null;
  email_type?: string | null;
  summary?: string | null;
  evidence_quotes?: string[];
  processing_status?: string;
  is_simulated_demo?: boolean;
  received_at?: string | null;
}

export interface NotificationItem {
  id?: string;
  notification_id?: string;
  complaint_id: string;
  title: string;
  message: string;
  category: string;
  read: boolean;
  created_at: string;
  read_at?: string | null;
}

export interface FollowUpResponse {
  task_id: string;
  complaint_id: string;
  status: string;
  message: string;
}

export interface SimulateReplyResponse {
  simulated_demo_update: boolean;
  stage: string;
  agent_run: Record<string, unknown>;
  complaint: ComplaintRecord;
}

export interface TrackingCheckUpdatesResponse {
  run_id?: string | null;
  status: string;
  gmail_connected?: boolean;
  message?: string;
  fetched_count: number;
  relevant_count: number;
  updates_applied: number;
  queued_for_review: number;
  duplicates_skipped: number;
  errors: string[];
  results: Record<string, unknown>[];
}

export interface GovRegistryEntry {
  id: string;
  jurisdiction_type: string;
  state_or_ut?: string;
  platform_name: string;
  authority_name: string;
  portal_url: string;
  classification: string;
  auth_requirement?: string;
  verification_date?: string;
}

export interface GovRegistrySummaryResponse {
  registry: {
    version?: string;
    last_verified_date?: string;
    coverage_summary?: {
      states_covered?: number;
      union_territories_covered?: number;
      central_platforms?: number;
      shared_providers?: number;
    };
    entries?: GovRegistryEntry[];
  };
}

export interface TrackingStatusResponse {
  internal_complaint_id: string;
  reference_number: string;
  app_mode?: "demo" | "production" | string;
  is_demo?: boolean;
  government_id?: string | null;
  citizen_provided_official_id?: string | null;
  authority_id: string;
  authority_name: string;
  intended_authority_email?: string | null;
  demo_recipient_email?: string | null;
  sender_email?: string | null;
  gmail_message_id?: string | null;
  gmail_thread_id?: string | null;
  submission_method: IntegrationMethod;
  status: ComplaintStatus;
  internal_status?: string | null;
  official_status?: string | null;
  normalized_official_status?: string | null;
  government_status?: string | null;
  work_completion_percentage?: number | null;
  expected_completion_date?: string | null;
  supports_status_retrieval: boolean;
  authority_portal_url?: string | null;
  handoff_instructions?: string | null;
  last_status_sync_at?: string | null;
  location?: Partial<LocationInfo> | null;
  resolution_feedback?: ResolutionFeedbackInfo | null;
  email_updates?: EmailUpdateMessage[];
  follow_up_tasks?: { task_id: string; channel: string; message: string; created_at: string }[];
  status_history: StatusHistoryEntry[];
  submissions: SubmissionRecordEntry[];
}

export interface TrackingSyncResponse {
  internal_complaint_id: string;
  government_id?: string | null;
  authority_id: string;
  authority_name: string;
  status: ComplaintStatus;
  government_status?: string | null;
  supports_status_retrieval: boolean;
  sync_message: string;
  details?: Record<string, unknown>;
  last_status_sync_at: string;
}
