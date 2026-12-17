import React from "react";
import { CheckCircle2, Circle, Loader2, Sparkles } from "lucide-react";
import type { AnalyzeProgressEvent } from "../../types/api";

interface AIProcessingProps {
  previewUrl: string | null;
  mode: "analyzing" | "submitting";
  authorityName?: string;
  stageProgress?: Record<string, AnalyzeProgressEvent>;
}

const ANALYSIS_STAGES: Array<{ key: string; label: string }> = [
  { key: "optimizing_photo", label: "Optimizing photograph" },
  { key: "identifying_problem", label: "Identifying civic problem" },
  { key: "detecting_location", label: "Detecting location" },
  { key: "finding_authority", label: "Finding responsible authority" },
  { key: "retrieving_rag", label: "Retrieving government information" },
  { key: "preparing_complaint", label: "Preparing complaint" },
];

const SUBMISSION_STAGES: Array<{ key: string; label: string }> = [
  { key: "uploading_evidence", label: "Uploading confirmed evidence photo" },
  { key: "dispatching", label: "Sending complaint payload via selected channel" },
  { key: "persisting", label: "Recording tracking reference & status history" },
];

/**
 * Displays real-time processing stage progress and intermediate findings immediately as they
 * arrive from the backend without artificial waiting timers or scanning animations.
 */
export const AIProcessing: React.FC<AIProcessingProps> = ({
  previewUrl,
  mode,
  authorityName,
  stageProgress = {},
}) => {
  const stages = mode === "analyzing" ? ANALYSIS_STAGES : SUBMISSION_STAGES;
  const heading =
    mode === "analyzing"
      ? "Analyzing Issue & Resolving Authority"
      : `Submitting to ${authorityName || "Target Authority"}`;

  const issueData = stageProgress.identifying_problem?.data;
  const locData = stageProgress.detecting_location?.data;
  const authData = stageProgress.finding_authority?.data;
  const ragData = stageProgress.retrieving_rag?.data;
  const hasPartialFindings = Boolean(issueData || locData || authData || ragData);

  return (
    <section
      aria-live="polite"
      aria-label={heading}
      className="rounded-3xl border border-[#E2E8F0] bg-white p-6 sm:p-8 shadow-xs"
    >
      <div className="grid grid-cols-1 md:grid-cols-[240px_1fr] gap-6 items-start">
        {previewUrl ? (
          <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-slate-900">
            <img
              src={previewUrl}
              alt="Civic issue under AI analysis"
              className="h-52 w-full object-cover"
            />
          </div>
        ) : null}

        <div className="space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-[#2563EB]">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{mode === "analyzing" ? "Real-time AI + RAG Pipeline" : "Secure Authority Dispatch"}</span>
          </div>

          <div className="flex items-center gap-3">
            <Loader2 className="h-5 w-5 animate-spin text-[#2563EB] shrink-0" aria-hidden="true" />
            <h2 className="text-lg sm:text-xl font-bold text-[#0F172A]">{heading}</h2>
          </div>

          <p className="text-sm text-[#64748B]">
            {mode === "analyzing"
              ? "Running image optimization, vision detection, and location lookup concurrently to prepare your review."
              : "Finalizing your confirmed submission and recording an official tracking update."}
          </p>

          <ul className="space-y-2 border-t border-slate-100 pt-3">
            {stages.map(({ key, label }) => {
              const evt = stageProgress[key];
              const status = evt?.status ?? (mode === "submitting" ? "in_progress" : "pending");
              return (
                <li key={key} className="flex items-center justify-between gap-2 text-xs sm:text-sm text-[#0F172A]">
                  <span className="flex items-center gap-2.5">
                    {status === "completed" ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" aria-hidden="true" />
                    ) : status === "in_progress" ? (
                      <Loader2 className="h-4 w-4 animate-spin text-[#2563EB] shrink-0" aria-hidden="true" />
                    ) : (
                      <Circle className="h-3.5 w-3.5 text-slate-300 shrink-0" aria-hidden="true" />
                    )}
                    <span className={status === "completed" ? "font-medium text-emerald-950" : ""}>{label}</span>
                  </span>
                  {evt?.ms !== undefined ? (
                    <span className="text-[11px] font-mono text-[#64748B] shrink-0">{Math.round(evt.ms)} ms</span>
                  ) : null}
                </li>
              );
            })}
          </ul>

          {mode === "analyzing" && hasPartialFindings ? (
            <div className="rounded-2xl border border-blue-100 bg-blue-50/50 p-3 space-y-1.5 text-xs text-[#0F172A]">
              {issueData?.issue_label ? (
                <p>
                  <span className="font-semibold">Detected Issue:</span>{" "}
                  {String(issueData.issue_label)}{" "}
                  {issueData.severity ? `(${String(issueData.severity)})` : ""}
                </p>
              ) : null}
              {locData?.formatted_address ? (
                <p>
                  <span className="font-semibold">Location:</span> {String(locData.formatted_address)}
                </p>
              ) : null}
              {authData?.authority_name ? (
                <p>
                  <span className="font-semibold">Authority:</span> {String(authData.authority_name)}
                </p>
              ) : null}
              {ragData?.sources_count !== undefined ? (
                <p>
                  <span className="font-semibold">Official Guidelines Matched:</span>{" "}
                  {String(ragData.sources_count)} document chunk(s)
                </p>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
};
