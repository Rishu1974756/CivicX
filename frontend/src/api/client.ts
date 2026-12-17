import type {
  AnalyzeProgressEvent,
  AuthorityIntegrationItem,
  AuthorityMetadataSummary,
  CanonicalIssueSummary,
  ComplaintRecord,
  ComplaintsSummary,
  FollowUpResponse,
  ForgotPasswordResponse,
  GoogleAuthUrlResponse,
  GoogleCallbackResponse,
  GovRegistrySummaryResponse,
  IndianCityRecord,
  IndianStateRecord,
  LoginHistoryEntry,
  NotificationItem,
  PreparedComplaintDraft,
  SectorSummary,
  SimulateReplyResponse,
  TrackingCheckUpdatesResponse,
  TrackingStatusResponse,
  TrackingSyncResponse,
  UpdateDraftPayload,
  UserProfile,
} from "../types/api";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const TOKEN_STORAGE_KEY = "ocr_access_token";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "API_ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage unavailability
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers ?? {});

  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  const text = await response.text();
  let data: Record<string, unknown> = {};
  if (text) {
    try {
      data = JSON.parse(text) as Record<string, unknown>;
    } catch {
      data = {};
    }
  }

  if (!response.ok) {
    const message =
      (typeof data.message === "string" && data.message) ||
      (typeof data.detail === "string" && data.detail) ||
      `Request failed (${response.status})`;
    const code = typeof data.error === "string" ? data.error : "HTTP_ERROR";
    throw new ApiError(message, response.status, code);
  }

  return data as T;
}

export const apiClient = {
  // Auth
  register(payload: {
    full_name: string;
    mobile_number: string;
    email: string;
    password: string;
  }) {
    return request<{ access_token: string; user: UserProfile }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  login(payload: { email: string; password: string }) {
    return request<{ access_token: string; user: UserProfile }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getGoogleAuthUrl() {
    return request<GoogleAuthUrlResponse>("/api/auth/google/url");
  },

  getGmailAuthUrl(nextPath = "/profile") {
    return request<{ authorization_url: string; configured: boolean; redirect_uri: string; scopes: string[] }>(
      `/api/auth/gmail/url?next=${encodeURIComponent(nextPath)}`,
    );
  },

  getGmailStatus() {
    return request<import("../types/api").GmailConnectionStatus>("/api/auth/gmail/status");
  },

  disconnectGmail() {
    return request<{ disconnected: boolean; revoked_at_google: boolean; message: string }>(
      "/api/auth/gmail/disconnect",
      { method: "POST" },
    );
  },

  deleteAccount() {
    return request<{ deleted: boolean; message: string; summary?: Record<string, number> }>(
      "/api/auth/account",
      { method: "DELETE" },
    );
  },

  googleCallback(payload: { code: string; state: string }) {
    return request<GoogleCallbackResponse>("/api/auth/google/callback", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  linkGoogleAccount(payload: { link_token: string; password: string }) {
    return request<{ access_token: string; user: UserProfile }>("/api/auth/google/link", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  forgotPassword(payload: { email: string }) {
    return request<ForgotPasswordResponse>("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getMe() {
    return request<{ user: UserProfile; login_history: LoginHistoryEntry[] }>("/api/auth/me");
  },

  updateProfile(payload: { full_name: string; mobile_number: string }) {
    return request<UserProfile>("/api/auth/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  logout() {
    return request<{ logged_out: boolean; message: string }>("/api/auth/logout", {
      method: "POST",
    });
  },

  // Authorities, Geo & Integrations
  listAuthorities() {
    return request<{ authorities: AuthorityMetadataSummary[]; total: number }>("/api/authorities");
  },

  getAuthorityRegistry() {
    return request<GovRegistrySummaryResponse>("/api/authorities/registry");
  },

  listSectors() {
    return request<{ sectors: SectorSummary[]; issues?: CanonicalIssueSummary[] }>("/api/authorities/sectors");
  },

  listStates() {
    return request<{ states: IndianStateRecord[]; total: number }>("/api/authorities/states");
  },

  listCities(stateId?: string) {
    const qs = stateId ? `?state_id=${encodeURIComponent(stateId)}` : "";
    return request<{ cities: IndianCityRecord[]; total: number }>(`/api/authorities/cities${qs}`);
  },

  listIntegrations() {
    return request<{ integrations: AuthorityIntegrationItem[]; total: number }>("/api/integrations");
  },

  // Complaints Workflow
  async analyzeComplaint(
    formData: FormData,
    onProgress?: (event: AnalyzeProgressEvent) => void,
  ): Promise<PreparedComplaintDraft> {
    if (!onProgress) {
      return request<PreparedComplaintDraft>("/api/complaints/analyze", {
        method: "POST",
        body: formData,
      });
    }

    const token = getStoredToken();
    const headers = new Headers();
    headers.set("Accept", "application/x-ndjson, application/json");
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(`${API_BASE_URL}/api/complaints/analyze`, {
      method: "POST",
      headers,
      body: formData,
    });

    const contentType = (response.headers.get("Content-Type") || "").toLowerCase();
    if (response.ok && contentType.includes("application/x-ndjson") && response.body) {
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalDraft: PreparedComplaintDraft | null = null;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newlineIdx = buffer.indexOf("\n");
        while (newlineIdx !== -1) {
          const line = buffer.slice(0, newlineIdx).trim();
          buffer = buffer.slice(newlineIdx + 1);
          if (line) {
            const evt = JSON.parse(line) as AnalyzeProgressEvent;
            if (evt.stage === "error") {
              throw new ApiError(
                evt.message || "Analysis failed.",
                evt.status_code || 500,
                evt.error || "ANALYSIS_ERROR",
              );
            }
            if (evt.stage === "complete" && evt.draft) {
              finalDraft = evt.draft;
            } else {
              onProgress(evt);
            }
          }
          newlineIdx = buffer.indexOf("\n");
        }
      }
      if (buffer.trim()) {
        const evt = JSON.parse(buffer.trim()) as AnalyzeProgressEvent;
        if (evt.stage === "error") {
          throw new ApiError(
            evt.message || "Analysis failed.",
            evt.status_code || 500,
            evt.error || "ANALYSIS_ERROR",
          );
        }
        if (evt.stage === "complete" && evt.draft) {
          finalDraft = evt.draft;
        }
      }
      if (!finalDraft) {
        throw new ApiError("Analysis stream ended before draft preparation completed.", 500);
      }
      return finalDraft;
    }

    const text = await response.text();
    let data: Record<string, unknown> = {};
    if (text) {
      try {
        data = JSON.parse(text) as Record<string, unknown>;
      } catch {
        data = {};
      }
    }
    if (!response.ok) {
      const message =
        (typeof data.message === "string" && data.message) ||
        (typeof data.detail === "string" && data.detail) ||
        `Request failed (${response.status})`;
      const code = typeof data.error === "string" ? data.error : "HTTP_ERROR";
      throw new ApiError(message, response.status, code);
    }
    return data as unknown as PreparedComplaintDraft;
  },

  updateDraft(analysisId: string, payload: UpdateDraftPayload) {
    return request<PreparedComplaintDraft>(`/api/complaints/drafts/${analysisId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  changeDraftCategory(analysisId: string, issueType: string, descriptionOverride?: string) {
    return request<PreparedComplaintDraft>(`/api/complaints/drafts/${analysisId}/change-category`, {
      method: "POST",
      body: JSON.stringify({
        issue_type: issueType,
        ...(descriptionOverride ? { description_override: descriptionOverride } : {}),
      }),
    });
  },

  reselectAuthority(analysisId: string, authorityId: string, roadOwnership?: string) {
    return request<PreparedComplaintDraft>(`/api/complaints/drafts/${analysisId}/reselect-authority`, {
      method: "POST",
      body: JSON.stringify({
        authority_id: authorityId,
        ...(roadOwnership ? { road_ownership: roadOwnership } : {}),
      }),
    });
  },

  discardDraft(analysisId: string) {
    return request<{ discarded: boolean }>(`/api/complaints/drafts/${analysisId}`, {
      method: "DELETE",
    });
  },

  confirmComplaint(payload: {
    analysis_id: string;
    authority_id?: string;
    landmark_override?: string;
    formal_description_override?: string;
    idempotency_key?: string;
    confirmed?: boolean;
    share_personal_info?: boolean;
    share_public_image?: boolean;
    location_confirmed?: boolean;
  }) {
    return request<ComplaintRecord>("/api/complaints/confirm", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  listMyComplaints(params?: { status?: string; page?: number; limit?: number }) {
    const query = new URLSearchParams();
    if (params?.status && params.status !== "ALL") query.set("status", params.status);
    if (params?.page) query.set("page", String(params.page));
    if (params?.limit) query.set("limit", String(params.limit));
    const qs = query.toString();
    return request<{ complaints: ComplaintRecord[]; summary: ComplaintsSummary; pagination?: { page: number; limit: number; total: number; total_pages: number } }>(
      `/api/complaints${qs ? `?${qs}` : ""}`,
    );
  },

  getComplaintDetail(internalId: string) {
    return request<ComplaintRecord>(`/api/complaints/${internalId}`);
  },

  retryComplaint(internalId: string, verifiedNotSubmitted = false) {
    return request<ComplaintRecord>(`/api/complaints/${internalId}/retry`, {
      method: "POST",
      body: JSON.stringify({ verified_not_submitted: verifiedNotSubmitted }),
    });
  },

  recordCitizenReference(internalId: string, payload: { official_reference_id: string; notes?: string }) {
    return request<ComplaintRecord>(`/api/complaints/${internalId}/citizen-reference`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  submitResolutionFeedback(
    internalId: string,
    payload: {
      resolution_status: "confirmed_resolved" | "still_unresolved" | "not_checked";
      comments?: string;
      photo?: File | null;
    },
  ) {
    if (payload.photo) {
      const form = new FormData();
      form.append("resolution_status", payload.resolution_status);
      if (payload.comments) form.append("comments", payload.comments);
      form.append("photo", payload.photo);
      return request<ComplaintRecord>(`/api/complaints/${internalId}/resolution-feedback`, {
        method: "POST",
        body: form,
      });
    }
    return request<ComplaintRecord>(`/api/complaints/${internalId}/resolution-feedback`, {
      method: "POST",
      body: JSON.stringify({
        resolution_status: payload.resolution_status,
        comments: payload.comments,
      }),
    });
  },

  createFollowUp(internalId: string, payload: { confirmed: boolean; channel?: string; message?: string }) {
    return request<FollowUpResponse>(`/api/complaints/${internalId}/follow-up`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  simulateDemoReply(
    internalId: string,
    payload: {
      stage: "acknowledgement" | "work_started" | "resolution";
      official_ticket_id?: string;
      work_completion_percentage?: number;
      expected_completion_date?: string;
    },
  ) {
    return request<SimulateReplyResponse>(`/api/complaints/demo/simulate-reply/${internalId}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getTrackingStatus(internalId: string) {
    return request<TrackingStatusResponse>(`/api/tracking/${internalId}`);
  },

  syncComplaintStatus(internalId: string) {
    return request<TrackingSyncResponse>(`/api/tracking/${internalId}/sync`, {
      method: "POST",
    });
  },

  checkTrackingUpdates() {
    return request<TrackingCheckUpdatesResponse>("/api/tracking/check-updates", {
      method: "POST",
    });
  },

  // Notifications
  listNotifications(unreadOnly = false, limit = 30) {
    const qs = `?unread_only=${unreadOnly ? "true" : "false"}&limit=${limit}`;
    return request<{ notifications: NotificationItem[]; unread_count: number }>(`/api/notifications${qs}`);
  },

  markNotificationRead(notificationId: string) {
    return request<{ marked_read: boolean; id: string }>(`/api/notifications/${notificationId}/read`, {
      method: "POST",
    });
  },

  markAllNotificationsRead() {
    return request<{ marked_count: number }>("/api/notifications/read-all", {
      method: "POST",
    });
  },
};
