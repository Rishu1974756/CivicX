import React from "react";
import type { ComplaintStatus, IntegrationMethod } from "../types/api";

const STATUS_STYLES: Record<ComplaintStatus, string> = {
  Prepared: "bg-slate-100 text-slate-700 border-slate-200",
  Submitted: "bg-blue-50 text-blue-700 border-blue-200",
  "Submission Failed": "bg-rose-50 text-rose-700 border-rose-200",
  "Awaiting Citizen Action": "bg-amber-50 text-amber-800 border-amber-200",
  "Government Status Unavailable": "bg-slate-100 text-slate-600 border-slate-200",
  "Government Assigned": "bg-indigo-50 text-indigo-700 border-indigo-200",
  "Government Resolved": "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Government Rejected": "bg-red-50 text-red-700 border-red-200",
};

const SEVERITY_STYLES: Record<string, string> = {
  LOW: "bg-slate-100 text-slate-700",
  MEDIUM: "bg-amber-100 text-amber-800",
  HIGH: "bg-orange-100 text-orange-800",
  CRITICAL: "bg-rose-100 text-rose-800",
};

const METHOD_LABELS: Record<IntegrationMethod, { label: string; style: string }> = {
  official_api: { label: "Official API", style: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  authorized_partner: { label: "Authorized Partner", style: "bg-teal-50 text-teal-700 border-teal-200" },
  official_portal_handoff: { label: "Official Portal Handoff", style: "bg-amber-50 text-amber-800 border-amber-200" },
  official_email: { label: "Official Email", style: "bg-blue-50 text-blue-700 border-blue-200" },
  manual_submission_assistance: { label: "Manual Assistance", style: "bg-slate-100 text-slate-700 border-slate-200" },
};

export const StatusBadge: React.FC<{ status: ComplaintStatus }> = ({ status }) => (
  <span
    className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
      STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700 border-slate-200"
    }`}
  >
    {status}
  </span>
);

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => (
  <span
    className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-bold tracking-wide ${
      SEVERITY_STYLES[severity.toUpperCase()] ?? "bg-slate-100 text-slate-700"
    }`}
  >
    {severity.toUpperCase()}
  </span>
);

export const IntegrationMethodBadge: React.FC<{ method: IntegrationMethod }> = ({ method }) => {
  const cfg = METHOD_LABELS[method] ?? { label: method, style: "bg-slate-100 text-slate-700 border-slate-200" };
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.style}`}>
      {cfg.label}
    </span>
  );
};
