import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  Mail,
  PlusCircle,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  isEmailDispatchedComplaint,
  isOfficiallyRegisteredComplaint,
  isPortalHandoffComplaint,
} from "../../config/designTokens";
import type { ComplaintRecord } from "../../types/api";
import { IntegrationMethodBadge, StatusBadge } from "../StatusBadge";
import { Button } from "../shared/Button";

interface SubmissionResultProps {
  complaint: ComplaintRecord;
  onStartAnother: () => void;
}

export const SubmissionResult: React.FC<SubmissionResultProps> = ({ complaint, onStartAnother }) => {
  const [copied, setCopied] = useState(false);

  const ambiguousOutcome = Boolean(complaint.submission_result.raw_summary?.ambiguous_outcome);
  const officiallyRegistered = isOfficiallyRegisteredComplaint(complaint);
  const emailSent = isEmailDispatchedComplaint(complaint);
  const portalHandoff = isPortalHandoffComplaint(complaint) || complaint.submission_method === "official_portal_handoff";
  const failed = complaint.status === "Submission Failed";

  const copySummary = async () => {
    const text = [
      `CivicX Reference: ${complaint.reference_number || complaint.internal_complaint_id}`,
      `Category: ${complaint.category_name} (${complaint.category_id})`,
      `Location: ${complaint.address} (${complaint.latitude}, ${complaint.longitude})`,
      `Description: ${complaint.formal_description}`,
      `Impact: ${complaint.public_safety_impact}`,
      `Action Required: ${complaint.action_required}`,
      complaint.image_url ? `Evidence Photo: ${complaint.image_url}` : "",
    ]
      .filter(Boolean)
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    } catch {
      // Clipboard API unavailable
    }
  };

  let bannerBg = "border-slate-200 bg-white";
  let title = "Submission Processed";
  let subtitle = complaint.submission_result.message;
  let icon = <CheckCircle2 className="h-7 w-7 text-[#2563EB]" aria-hidden="true" />;

  if (ambiguousOutcome) {
    bannerBg = "border-amber-200 bg-amber-50/80";
    title = "Submission Outcome Unverified";
    icon = <AlertTriangle className="h-7 w-7 text-[#D97706]" aria-hidden="true" />;
  } else if (officiallyRegistered) {
    bannerBg = "border-emerald-200 bg-emerald-50/70";
    title = "Officially Registered with Authority";
    icon = <CheckCircle2 className="h-7 w-7 text-[#059669]" aria-hidden="true" />;
  } else if (emailSent) {
    bannerBg = "border-blue-200 bg-blue-50/70";
    title = "Official Grievance Email Dispatched";
    icon = <Mail className="h-7 w-7 text-[#2563EB]" aria-hidden="true" />;
  } else if (portalHandoff) {
    bannerBg = "border-amber-200 bg-amber-50/80";
    title = "Official Portal Handoff Required";
    icon = <ExternalLink className="h-7 w-7 text-[#D97706]" aria-hidden="true" />;
  } else if (failed) {
    bannerBg = "border-rose-200 bg-rose-50/80";
    title = "Automatic Submission Did Not Succeed";
    icon = <XCircle className="h-7 w-7 text-[#DC2626]" aria-hidden="true" />;
  }

  return (
    <div className="space-y-5">
      <section aria-label="Submission outcome" className={`rounded-3xl border p-6 sm:p-8 shadow-xs ${bannerBg}`}>
        <div className="flex flex-col sm:flex-row sm:items-start gap-4">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white shadow-xs">
            {icon}
          </div>
          <div className="min-w-0 flex-1 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={complaint.status} />
              <IntegrationMethodBadge method={complaint.submission_method} />
              {complaint.app_mode === "demo" || complaint.is_demo ? (
                <span className="rounded-full bg-amber-100 border border-amber-300 px-2.5 py-0.5 text-[11px] font-bold uppercase text-amber-900">
                  Demonstration Only
                </span>
              ) : null}
            </div>
            <h2 className="text-xl sm:text-2xl font-bold text-[#0F172A]">{title}</h2>
            <p className="text-sm leading-relaxed text-[#0F172A]">{subtitle}</p>

            {complaint.app_mode === "demo" || complaint.is_demo ? (
              <div className="rounded-xl border border-amber-300 bg-amber-50/90 px-3.5 py-2.5 text-xs text-amber-950 space-y-1">
                <p className="font-bold">Demonstration Dispatch Summary (No Real Government Complaint Filed)</p>
                {complaint.sender_email ? (
                  <p>
                    Sent From Your Gmail: <strong className="font-mono">{complaint.sender_email}</strong>
                  </p>
                ) : null}
                <p>
                  Intended Authority: <strong>{complaint.authority_name}</strong>
                  {complaint.intended_authority_email ? ` (${complaint.intended_authority_email})` : ""}
                </p>
                <p>
                  Actual Demo Recipient:{" "}
                  <strong className="font-mono">
                    {complaint.demo_recipient_email || "Local Demo Record"}
                  </strong>
                </p>
              </div>
            ) : null}

            {emailSent ? (
              <p className="rounded-xl border border-blue-200 bg-white/80 px-3.5 py-2 text-xs text-blue-950">
                Sending an official email delivers your grievance package to the authority inbox, but it is not an official ticket number unless the department replies with one.
              </p>
            ) : null}

            {ambiguousOutcome ? (
              <p className="rounded-xl border border-amber-300 bg-white/80 px-3.5 py-2 text-xs text-amber-950">
                Do not resubmit blindly. Open Complaint Details to sync official status and confirm whether the first attempt already registered.
              </p>
            ) : null}
          </div>
        </div>

        {/* Key Reference Identifiers */}
        <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">CivicX Reference</p>
            <p className="mt-1 font-mono text-sm font-bold text-[#0F172A]">
              {complaint.reference_number || complaint.internal_complaint_id}
            </p>
            {complaint.reference_number && complaint.reference_number !== complaint.internal_complaint_id ? (
              <p className="mt-0.5 font-mono text-[11px] text-[#64748B]">ID: {complaint.internal_complaint_id}</p>
            ) : null}
          </div>

          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">
              Government Complaint ID
            </p>
            <p className="mt-1 font-mono text-sm font-bold text-[#0F172A]">
              {complaint.government_id || "Not issued automatically"}
            </p>
          </div>

          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-4 sm:col-span-2 lg:col-span-1">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">Authority</p>
            <p className="mt-1 text-sm font-bold text-[#0F172A] truncate">{complaint.authority_name}</p>
            <p className="mt-0.5 text-xs text-[#64748B] truncate">{complaint.category_name}</p>
          </div>
        </div>

        {portalHandoff ? (
          <div className="mt-5 rounded-2xl border border-amber-200 bg-white p-4 sm:p-5 space-y-3">
            <p className="text-xs font-bold uppercase tracking-wide text-[#D97706]">Portal Filing Package</p>
            {complaint.handoff_instructions ? (
              <p className="text-xs sm:text-sm text-[#0F172A]">{complaint.handoff_instructions}</p>
            ) : null}
            <div className="flex flex-wrap gap-2.5">
              {complaint.authority_portal_url ? (
                <a
                  href={complaint.authority_portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[#D97706] px-4 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-amber-700"
                >
                  Open {complaint.authority_name} Portal
                  <ExternalLink className="h-4 w-4" aria-hidden="true" />
                </a>
              ) : null}
              <Button type="button" variant="outline" size="md" onClick={() => void copySummary()}>
                {copied ? <Check className="h-4 w-4 text-[#059669]" aria-hidden="true" /> : <Copy className="h-4 w-4" aria-hidden="true" />}
                {copied ? "Copied Complaint Summary" : "Copy Complaint Summary"}
              </Button>
            </div>
          </div>
        ) : null}

        <div className="mt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-t border-slate-200/70 pt-5">
          <Link
            to={`/complaints/${complaint.internal_complaint_id}`}
            className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-[#1D4ED8]"
          >
            View Tracking &amp; Details
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>

          <Button type="button" variant="outline" size="md" onClick={onStartAnother}>
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            Report Another Issue
          </Button>
        </div>
      </section>
    </div>
  );
};
