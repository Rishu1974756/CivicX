import type { ComplaintRecord, ComplaintStatus, IntegrationMethod } from "../types/api";

/**
 * Centralized design tokens and honest UI helpers for the authenticated CivicX citizen workspace.
 */
export const CIVICX_COLORS = {
  primary: "#2563EB",
  primaryHover: "#1D4ED8",
  emerald: "#059669",
  navy: "#0F172A",
  secondaryText: "#64748B",
  background: "#F8FAFC",
  surface: "#FFFFFF",
  border: "#E2E8F0",
  warning: "#D97706",
  error: "#DC2626",
} as const;

export const MAX_EVIDENCE_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_IMAGE_EXTENSIONS = ["JPG", "JPEG", "PNG", "WEBP"] as const;

/**
 * True only when a complaint received an authoritative registration ID from a government API/partner,
 * not merely an outgoing official email or prepared portal handoff.
 */
export function isOfficiallyRegisteredComplaint(c: Pick<ComplaintRecord, "status" | "government_id" | "submission_method">): boolean {
  if (c.status === "Government Assigned" || c.status === "Government Resolved" || c.status === "Government Rejected") {
    return true;
  }
  if (c.status === "Submitted" && Boolean(c.government_id)) {
    return true;
  }
  return c.status === "Submitted" && (c.submission_method === "official_api" || c.submission_method === "authorized_partner");
}

/**
 * True only when the complaint holds a verified resolution status.
 */
export function isVerifiedResolvedComplaint(status: ComplaintStatus): boolean {
  return status === "Government Resolved";
}

export function isAwaitingCitizenComplaint(status: ComplaintStatus): boolean {
  return status === "Prepared" || status === "Awaiting Citizen Action";
}

export function isEmailDispatchedComplaint(c: Pick<ComplaintRecord, "status" | "submission_method" | "government_id">): boolean {
  return c.submission_method === "official_email" && c.status === "Submitted" && !c.government_id;
}

export function isPortalHandoffComplaint(c: Pick<ComplaintRecord, "status" | "submission_method">): boolean {
  return c.submission_method === "official_portal_handoff" && c.status === "Awaiting Citizen Action";
}

export function getSubmissionMethodPlainLabel(method: IntegrationMethod): string {
  switch (method) {
    case "official_api":
      return "Authorized Government API";
    case "authorized_partner":
      return "Authorized Partner Integration";
    case "official_email":
      return "Official Grievance Email";
    case "official_portal_handoff":
      return "Official Government Portal";
    case "manual_submission_assistance":
      return "Manual Submission Guide";
  }
}

export function getTimeOfDayGreeting(date = new Date()): string {
  const hour = date.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export function extractFirstName(fullName?: string | null): string {
  const trimmed = (fullName || "").trim();
  if (!trimmed) return "Citizen";
  return trimmed.split(/\s+/)[0] || "Citizen";
}

export function getUserInitials(fullName?: string | null, email?: string | null): string {
  const cleaned = (fullName || "").trim();
  if (cleaned) {
    const parts = cleaned.split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0] ?? ""}${parts[parts.length - 1][0] ?? ""}`.toUpperCase();
    }
    return cleaned.slice(0, 2).toUpperCase();
  }
  const emailPart = (email || "CX").trim();
  return emailPart.slice(0, 2).toUpperCase();
}

export function formatReadableDateTime(value?: string | null): string {
  if (!value) return "Unavailable";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatShortDate(value?: string | null): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}
