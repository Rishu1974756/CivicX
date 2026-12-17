import React from "react";
import { AlertTriangle, Building2, ExternalLink, Info, Loader2 } from "lucide-react";
import { getSubmissionMethodPlainLabel } from "../../config/designTokens";
import type { PreparedComplaintDraft } from "../../types/api";
import { IntegrationMethodBadge } from "../StatusBadge";

interface AuthorityCardProps {
  draft: PreparedComplaintDraft;
  switchingId: string | null;
  onReselectAuthority: (authorityId: string, roadOwnership?: string) => void;
}

function getChannelExplanation(draft: PreparedComplaintDraft): string {
  switch (draft.integration_method) {
    case "official_api":
      return draft.authority_configured
        ? "Direct official API integration is configured. Upon confirmation, CivicX will submit directly and store your government complaint ID."
        : "This authority defines an official API integration, but live API credentials are not configured yet — automatic submission may fail or require manual portal submission.";
    case "authorized_partner":
      return "Submitted through an authorized government integration partner to create an official ticket.";
    case "official_email":
      return "CivicX sends your formatted complaint to a verified authority grievance inbox. Email delivery alone does not guarantee an official ticket ID.";
    case "official_portal_handoff":
      return "Direct API submission is unavailable for this authority. CivicX prepares the exact category & summary so you can file directly on their official portal.";
    case "manual_submission_assistance":
      return "No verified API exists for this municipality. CivicX provides prepared complaint text and location details for manual filing.";
  }
}

export const AuthorityCard: React.FC<AuthorityCardProps> = ({
  draft,
  switchingId,
  onReselectAuthority,
}) => {
  return (
    <section
      aria-label="Target government authority"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-[#2563EB]">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#64748B]">
              Resolved Target Authority
            </p>
            <h3 className="text-base sm:text-lg font-bold text-[#0F172A]">{draft.authority_name}</h3>
            <p className="mt-0.5 text-xs text-[#64748B]">
              Jurisdiction: {draft.location.city ? `${draft.location.city}, ` : ""}
              {draft.location.state || "India"}
            </p>
          </div>
        </div>

        <IntegrationMethodBadge method={draft.integration_method} />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs sm:text-sm">
        <div>
          <span className="text-[#64748B]">Authority Category</span>
          <p className="mt-0.5 font-semibold text-[#0F172A]">{draft.category_name}</p>
        </div>
        <div>
          <span className="text-[#64748B]">Category Code</span>
          <p className="mt-0.5 font-mono font-semibold text-[#0F172A]">{draft.category_id}</p>
        </div>
        <div>
          <span className="text-[#64748B]">Submission Channel</span>
          <p className="mt-0.5 font-semibold text-[#0F172A]">
            {getSubmissionMethodPlainLabel(draft.integration_method)}
          </p>
        </div>
        {draft.authority_portal_url ? (
          <div>
            <span className="text-[#64748B]">Official Portal</span>
            <p className="mt-0.5 truncate">
              <a
                href={draft.authority_portal_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
              >
                {draft.authority_portal_url}
                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              </a>
            </p>
          </div>
        ) : null}
      </div>

      <div
        className={`flex items-start gap-2.5 rounded-2xl border px-4 py-3 text-xs sm:text-sm ${
          !draft.authority_configured && draft.integration_method === "official_api"
            ? "border-amber-200 bg-amber-50 text-amber-950"
            : "border-blue-100 bg-blue-50/70 text-slate-700"
        }`}
      >
        {!draft.authority_configured && draft.integration_method === "official_api" ? (
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
        ) : (
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
        )}
        <span>{getChannelExplanation(draft)}</span>
      </div>

      {draft.ambiguity_info?.is_ambiguous ? (
        <div
          role="alert"
          className="rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950 space-y-2.5"
        >
          <div>
            <p className="font-bold">Jurisdiction Clarification Needed</p>
            <p className="mt-0.5">{draft.ambiguity_info.ambiguity_reason}</p>
          </div>
          {draft.ambiguity_info.clarification_questions?.map((q) => (
            <div key={q.field} className="space-y-1.5">
              <p className="font-semibold text-amber-900">{q.label}</p>
              <div className="flex flex-wrap gap-2">
                {q.options.map((opt) => {
                  const currentOwned = draft.ambiguity_info?.road_ownership === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      disabled={switchingId !== null}
                      onClick={() => onReselectAuthority(draft.authority_id, opt.value)}
                      className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        currentOwned
                          ? "border-[#2563EB] bg-blue-50 text-[#2563EB]"
                          : "border-amber-300 bg-white text-amber-950 hover:bg-amber-100"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {draft.eligible_authorities.length > 1 ? (
        <div className="space-y-2 border-t border-slate-100 pt-3">
          <p className="text-xs font-semibold text-[#64748B]">
            Switch Eligible Authority ({draft.eligible_authorities.length} verified matches):
          </p>
          <div className="flex flex-wrap gap-2">
            {draft.eligible_authorities.map((candidate) => {
              const selected = candidate.authority_id === draft.authority_id;
              const isSwitching = switchingId === candidate.authority_id;
              return (
                <button
                  key={candidate.authority_id}
                  type="button"
                  disabled={selected || switchingId !== null}
                  onClick={() => onReselectAuthority(candidate.authority_id)}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40 ${
                    selected
                      ? "border-[#2563EB] bg-blue-50 font-semibold text-[#2563EB]"
                      : "border-[#E2E8F0] bg-white text-[#0F172A] hover:border-blue-300 hover:bg-slate-50"
                  }`}
                >
                  {isSwitching ? <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" /> : null}
                  {candidate.authority_name} ({candidate.submission_method.replace(/_/g, " ")})
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
    </section>
  );
};
