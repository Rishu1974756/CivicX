import React from "react";
import { CheckCircle2, Clock, ShieldCheck } from "lucide-react";
import { formatReadableDateTime } from "../../config/designTokens";
import type { ComplaintRecord } from "../../types/api";

interface ComplaintTimelineProps {
  complaint: ComplaintRecord;
}

const LIFECYCLE_STAGES = [
  { key: "submitted", label: "Submitted" },
  { key: "acknowledged", label: "Acknowledged" },
  { key: "registered", label: "Registered" },
  { key: "in_progress", label: "In Progress" },
  { key: "authority_resolved", label: "Authority Resolved" },
  { key: "citizen_confirmed", label: "Citizen Verified" },
] as const;

function resolveStageIndex(complaint: ComplaintRecord): number {
  const internal = (complaint.internal_status || "").toLowerCase();
  if (complaint.resolution_feedback?.status === "confirmed_resolved" || internal === "citizen_confirmed_resolution" || internal === "closed") {
    return 5;
  }
  if (complaint.status === "Government Resolved" || internal === "authority_reports_resolution") {
    return 4;
  }
  if (
    complaint.status === "Government Assigned" ||
    ["assigned", "inspection_scheduled", "inspection_completed", "work_scheduled", "in_progress"].includes(internal)
  ) {
    return 3;
  }
  if (Boolean(complaint.government_id) || ["officially_registered", "registered"].includes(internal)) {
    return 2;
  }
  if (internal === "acknowledged") {
    return 1;
  }
  return 0;
}

/**
 * Renders chronological complaint lifecycle events strictly from actual stored history,
 * explicitly distinguishing CivicX actions, simulated demo updates, and verified authority responses.
 */
export const ComplaintTimeline: React.FC<ComplaintTimelineProps> = ({ complaint }) => {
  const history = complaint.status_history ?? [];
  const stageIdx = resolveStageIndex(complaint);
  const workPct =
    typeof complaint.work_completion_percentage === "number" && Number.isFinite(complaint.work_completion_percentage)
      ? complaint.work_completion_percentage
      : null;

  const lifecycleHeader = (
    <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3 mb-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-bold text-[#0F172A]">
          Lifecycle Progress (Stage {stageIdx + 1} of {LIFECYCLE_STAGES.length}: {LIFECYCLE_STAGES[stageIdx].label})
        </span>
        <div className="flex flex-wrap items-center gap-2">
          {workPct !== null ? (
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-semibold text-[#2563EB]">
              Reported Physical Work: {workPct}%
            </span>
          ) : null}
          {complaint.expected_completion_date ? (
            <span className="rounded-full bg-slate-200/80 px-2.5 py-0.5 font-medium text-[#0F172A]">
              Reported ETA: {complaint.expected_completion_date}
            </span>
          ) : null}
        </div>
      </div>
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-1.5">
        {LIFECYCLE_STAGES.map((stage, i) => {
          const done = i <= stageIdx;
          return (
            <div key={stage.key} className="space-y-1">
              <div className={`h-1.5 w-full rounded-full ${done ? "bg-[#2563EB]" : "bg-slate-200"}`} />
              <p className={`text-[10px] leading-tight truncate ${done ? "font-semibold text-[#0F172A]" : "text-[#64748B]"}`}>
                {stage.label}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );

  if (history.length === 0) {
    return (
      <div className="space-y-3">
        {lifecycleHeader}
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-blue-50 text-[#2563EB]">
            <Clock className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-semibold text-[#0F172A]">Complaint Recorded ({complaint.status})</p>
            <p className="text-xs text-[#64748B]">
              Created on {formatReadableDateTime(complaint.created_at)}
            </p>
          </div>
        </div>
        {complaint.government_status ? (
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-[#059669]">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-semibold text-[#0F172A]">Latest Authority Status Note</p>
              <p className="text-xs text-[#0F172A]">{complaint.government_status}</p>
              {complaint.last_status_sync_at ? (
                <p className="text-[11px] text-[#64748B]">
                  Last synced: {formatReadableDateTime(complaint.last_status_sync_at)}
                </p>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <div>
      {lifecycleHeader}
      <ol className="space-y-4">
        {history.map((entry, idx) => {
          const isLast = idx === history.length - 1;
          const isSimulatedDemo =
            entry.status_type === "demo" ||
            entry.status_type === "simulated_email_agent" ||
            (entry.source || "").toLowerCase().includes("demo");
          const isVerifiedAuthorityUpdate = Boolean(
            !isSimulatedDemo &&
              entry.verified &&
              entry.source &&
              entry.source.toLowerCase() !== "civicx" &&
              entry.status_type !== "internal",
          );
          return (
            <li key={entry.id || `${entry.created_at}-${idx}`} className="relative flex gap-3.5">
              {!isLast ? (
                <span
                  aria-hidden="true"
                  className="absolute left-3.5 top-8 -bottom-4 w-px bg-slate-200"
                />
              ) : null}
              <span
                className={`relative z-10 mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border ${
                  isSimulatedDemo
                    ? "border-amber-300 bg-amber-50 text-[#D97706]"
                    : isVerifiedAuthorityUpdate
                      ? "border-emerald-200 bg-emerald-50 text-[#059669]"
                      : "border-blue-200 bg-blue-50 text-[#2563EB]"
                }`}
              >
                {isVerifiedAuthorityUpdate ? (
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                )}
              </span>

              <div className="min-w-0 flex-1 pb-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-bold text-[#0F172A]">{entry.new_status}</p>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                      isSimulatedDemo
                        ? "bg-amber-100 text-amber-900"
                        : isVerifiedAuthorityUpdate
                          ? "bg-emerald-50 text-[#059669]"
                          : "bg-slate-100 text-[#64748B]"
                    }`}
                  >
                    {isSimulatedDemo
                      ? "Simulated Demo Update"
                      : isVerifiedAuthorityUpdate
                        ? "Verified Authority Response"
                        : "CivicX Event"}
                  </span>
                </div>
                {entry.remarks ? (
                  <p className="mt-1 text-xs sm:text-sm text-[#0F172A]">{entry.remarks}</p>
                ) : null}
                <p className="mt-1 text-[11px] text-[#64748B]">
                  {formatReadableDateTime(entry.created_at)} &bull; Source: {entry.source}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
};
