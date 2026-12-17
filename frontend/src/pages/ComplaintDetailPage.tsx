import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  ImageOff,
  Mail,
  MapPin,
  RefreshCw,
  RotateCcw,
  Send,
} from "lucide-react";
import { useParams } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import { ComplaintTimeline } from "../components/complaints";
import { Button, ErrorState, SkeletonBlock } from "../components/shared";
import { IntegrationMethodBadge, SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { formatReadableDateTime, getSubmissionMethodPlainLabel } from "../config/designTokens";
import type { ComplaintRecord, TrackingStatusResponse } from "../types/api";

export const ComplaintDetailPage: React.FC = () => {
  const { internalId = "" } = useParams();

  const [complaint, setComplaint] = useState<ComplaintRecord | null>(null);
  const [tracking, setTracking] = useState<TrackingStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [imgBroken, setImgBroken] = useState(false);

  const [copiedRef, setCopiedRef] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [checkingInbox, setCheckingInbox] = useState(false);
  const [simulatingStage, setSimulatingStage] = useState<string | null>(null);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const [citizenRefInput, setCitizenRefInput] = useState("");
  const [citizenNotes, setCitizenNotes] = useState("");
  const [savingRef, setSavingRef] = useState(false);

  const [feedbackComments, setFeedbackComments] = useState("");
  const [feedbackPhoto, setFeedbackPhoto] = useState<File | null>(null);
  const [submittingFeedback, setSubmittingFeedback] = useState(false);

  const [followUpConfirmed, setFollowUpConfirmed] = useState(false);
  const [followUpNote, setFollowUpNote] = useState("");
  const [sendingFollowUp, setSendingFollowUp] = useState(false);

  const loadDetail = useCallback(async () => {
    if (!internalId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getComplaintDetail(internalId);
      setComplaint(data);
      setImgBroken(false);
      if (typeof apiClient.getTrackingStatus === "function") {
        apiClient
          .getTrackingStatus(internalId)
          .then((tr) => setTracking(tr))
          .catch(() => setTracking(null));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load complaint details.");
    } finally {
      setLoading(false);
    }
  }, [internalId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleSyncStatus = async () => {
    if (!complaint) return;
    setSyncing(true);
    setSyncMessage(null);
    setError(null);
    try {
      const res = await apiClient.syncComplaintStatus(complaint.internal_complaint_id);
      setSyncMessage(res.sync_message);
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sync official complaint status.");
    } finally {
      setSyncing(false);
    }
  };

  const handleCheckEmailUpdates = async () => {
    if (typeof apiClient.checkTrackingUpdates !== "function") return;
    setCheckingInbox(true);
    setSyncMessage(null);
    setError(null);
    try {
      const res = await apiClient.checkTrackingUpdates();
      setSyncMessage(
        `Inbox check (${res.status}): ${res.relevant_count} relevant email(s), ${res.updates_applied} update(s) applied.`,
      );
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not check tracking updates.");
    } finally {
      setCheckingInbox(false);
    }
  };

  const handleSimulateReply = async (stage: "acknowledgement" | "work_started" | "resolution") => {
    if (!complaint || typeof apiClient.simulateDemoReply !== "function") return;
    setSimulatingStage(stage);
    setSyncMessage(null);
    setError(null);
    try {
      const res = await apiClient.simulateDemoReply(complaint.internal_complaint_id, {
        stage,
        ...(stage === "acknowledgement" ? { official_ticket_id: `DEMO-${complaint.internal_complaint_id.slice(-6)}` } : {}),
        ...(stage === "work_started" ? { work_completion_percentage: 45, expected_completion_date: "2026-12-22" } : {}),
      });
      setComplaint(res.complaint);
      setSyncMessage(`Simulated ${stage.replace("_", " ")} reply processed cleanly by LangGraph tracking agent.`);
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run demo reply simulation.");
    } finally {
      setSimulatingStage(null);
    }
  };

  const handleResolutionFeedback = async (
    resolutionStatus: "confirmed_resolved" | "still_unresolved" | "not_checked",
  ) => {
    if (!complaint || typeof apiClient.submitResolutionFeedback !== "function") return;
    setSubmittingFeedback(true);
    setError(null);
    try {
      const updated = await apiClient.submitResolutionFeedback(complaint.internal_complaint_id, {
        resolution_status: resolutionStatus,
        comments: feedbackComments.trim() || undefined,
        photo: feedbackPhoto,
      });
      setComplaint(updated);
      setFeedbackComments("");
      setFeedbackPhoto(null);
      setSyncMessage(`Citizen verification recorded: ${resolutionStatus.replace("_", " ")}.`);
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save resolution feedback.");
    } finally {
      setSubmittingFeedback(false);
    }
  };

  const handleFollowUp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!complaint || !followUpConfirmed || typeof apiClient.createFollowUp !== "function") return;
    setSendingFollowUp(true);
    setError(null);
    try {
      const res = await apiClient.createFollowUp(complaint.internal_complaint_id, {
        confirmed: true,
        channel: "in_app_reminder",
        message: followUpNote.trim() || "Citizen requested a status follow-up reminder.",
      });
      setSyncMessage(res.message);
      setFollowUpConfirmed(false);
      setFollowUpNote("");
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not record follow-up.");
    } finally {
      setSendingFollowUp(false);
    }
  };

  const handleRetrySubmission = async () => {
    if (!complaint) return;
    setRetrying(true);
    setError(null);
    try {
      const updated = await apiClient.retryComplaint(complaint.internal_complaint_id, true);
      setComplaint(updated);
      setSyncMessage(updated.submission_result.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Retry failed.");
    } finally {
      setRetrying(false);
    }
  };

  const handleRecordCitizenRef = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!complaint || !citizenRefInput.trim()) return;
    setSavingRef(true);
    setError(null);
    try {
      const updated = await apiClient.recordCitizenReference(complaint.internal_complaint_id, {
        official_reference_id: citizenRefInput.trim(),
        notes: citizenNotes.trim() || undefined,
      });
      setComplaint(updated);
      setCitizenRefInput("");
      setCitizenNotes("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save reference ID.");
    } finally {
      setSavingRef(false);
    }
  };

  const copyReference = async () => {
    if (!complaint) return;
    const text = complaint.government_id || complaint.reference_number || complaint.internal_complaint_id;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedRef(true);
      setTimeout(() => setCopiedRef(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  };

  useEffect(() => {
    if (!complaint) return;
    const isActiveDemo =
      (complaint.app_mode === "demo" || complaint.is_demo) &&
      !["closed", "citizen_confirmed_resolution", "rejected"].includes(complaint.internal_status || "");
    if (!isActiveDemo || typeof apiClient.checkTrackingUpdates !== "function") return;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      void apiClient
        .checkTrackingUpdates()
        .then((res) => {
          if (res.updates_applied > 0) {
            setSyncMessage(`Automatically received ${res.updates_applied} new authority update(s) from Gmail.`);
            void loadDetail();
          }
        })
        .catch(() => {});
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [complaint, loadDetail]);

  if (loading) {
    return (
      <div className="space-y-4 max-w-4xl mx-auto">
        <SkeletonBlock className="h-10 w-64" />
        <SkeletonBlock className="h-56 w-full rounded-3xl" />
        <SkeletonBlock className="h-44 w-full rounded-3xl" />
      </div>
    );
  }

  if (error && !complaint) {
    return <ErrorState title="Complaint unavailable" message={error} onRetry={() => void loadDetail()} />;
  }

  if (!complaint) return null;

  const isDemoRecord = Boolean(complaint.app_mode === "demo" || complaint.is_demo);
  const osmUrl =
    complaint.location?.osm_url ||
    `https://www.openstreetmap.org/?mlat=${complaint.latitude.toFixed(6)}&mlon=${complaint.longitude.toFixed(6)}#map=18/${complaint.latitude.toFixed(6)}/${complaint.longitude.toFixed(6)}`;
  const gmapsUrl =
    complaint.location?.google_maps_url ||
    `https://www.google.com/maps?q=${complaint.latitude.toFixed(6)},${complaint.longitude.toFixed(6)}`;
  const showResolutionPrompt =
    complaint.status === "Government Resolved" ||
    ["authority_reports_resolution", "citizen_confirmed_resolution", "citizen_disputed_resolution"].includes(
      complaint.internal_status || "",
    );

  return (
    <div className="space-y-5 max-w-4xl mx-auto">
      {isDemoRecord ? (
        <section className="rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950 space-y-1">
          <p className="font-bold uppercase tracking-wide text-amber-900">
            Demonstration Record — Not an Official Government Filing
          </p>
          <p>
            {complaint.sender_email ? (
              <>
                From Citizen Gmail: <strong className="font-mono">{complaint.sender_email}</strong> &bull;{" "}
              </>
            ) : null}
            Intended Authority: <strong>{complaint.authority_name}</strong>
            {complaint.intended_authority_email ? ` (${complaint.intended_authority_email})` : ""} &bull; Demo
            Recipient: <strong className="font-mono">{complaint.demo_recipient_email || "Local Demo Log"}</strong>
          </p>
        </section>
      ) : null}

      {/* Header Summary Card */}
      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={complaint.status} />
              <SeverityBadge severity={complaint.severity} />
              <IntegrationMethodBadge method={complaint.submission_method} />
              {isDemoRecord ? (
                <span className="rounded-full bg-amber-100 border border-amber-300 px-2.5 py-0.5 text-[11px] font-bold uppercase text-amber-900">
                  Demo Mode
                </span>
              ) : null}
            </div>
            <h2 className="text-xl sm:text-2xl font-bold text-[#0F172A]">{complaint.category_name}</h2>
            <p className="text-xs sm:text-sm text-[#64748B]">
              Authority: <strong className="text-[#0F172A]">{complaint.authority_name}</strong> &bull;{" "}
              {getSubmissionMethodPlainLabel(complaint.submission_method)}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Button type="button" variant="outline" size="sm" onClick={() => void copyReference()}>
              {copiedRef ? <Check className="h-3.5 w-3.5 text-[#059669]" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
              {copiedRef ? "Copied ID" : "Copy ID"}
            </Button>
            {typeof apiClient.checkTrackingUpdates === "function" ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={checkingInbox}
                onClick={() => void handleCheckEmailUpdates()}
              >
                <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                Check for Updates
              </Button>
            ) : null}
            <Button
              type="button"
              variant="primary"
              size="sm"
              loading={syncing}
              onClick={() => void handleSyncStatus()}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Sync Government Status
            </Button>
          </div>
        </div>

        {syncMessage ? (
          <div
            role="status"
            className="rounded-2xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs sm:text-sm text-blue-950"
          >
            {syncMessage}
          </div>
        ) : null}

        {error ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs sm:text-sm text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : null}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 border-t border-slate-100 pt-4">
          <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">CivicX Reference</p>
            <p className="mt-1 font-mono text-xs sm:text-sm font-bold text-[#0F172A]">
              {complaint.reference_number || complaint.internal_complaint_id}
            </p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">Government ID</p>
            <p className="mt-1 font-mono text-xs sm:text-sm font-bold text-[#0F172A]">
              {complaint.government_id || complaint.citizen_provided_official_id || "Unavailable"}
            </p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#64748B]">Last Status Sync</p>
            <p className="mt-1 text-xs sm:text-sm font-semibold text-[#0F172A]">
              {formatReadableDateTime(complaint.last_status_sync_at || complaint.updated_at)}
            </p>
          </div>
        </div>
      </section>

      {/* Evidence Photo & Location */}
      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-5">
        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-4 shadow-xs flex flex-col justify-between">
          {complaint.image_url && !imgBroken ? (
            <img
              src={complaint.image_url}
              alt={complaint.category_name}
              onError={() => setImgBroken(true)}
              className="h-56 w-full rounded-2xl object-cover bg-slate-100"
            />
          ) : (
            <div className="flex h-56 flex-col items-center justify-center rounded-2xl border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 text-center">
              <ImageOff className="h-7 w-7 text-slate-400" aria-hidden="true" />
              <p className="mt-2 text-xs font-medium text-[#64748B]">
                Public image URL unavailable or could not load cleanly.
              </p>
            </div>
          )}
          <div className="mt-3 flex items-start gap-2 text-xs text-[#64748B]">
            <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-semibold text-[#0F172A] break-words">{complaint.address}</p>
              <p className="font-mono text-[11px] mt-0.5">
                {complaint.latitude.toFixed(6)}, {complaint.longitude.toFixed(6)}
              </p>
              <div className="mt-1.5 flex flex-wrap gap-3 text-[11px]">
                <a
                  href={osmUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
                >
                  OpenStreetMap
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
                <a
                  href={gmapsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-[#475569] hover:underline"
                >
                  Google Maps
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
              </div>
            </div>
          </div>
        </section>

        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-[#0F172A]">Complaint Narrative</h3>
          <p className="text-sm leading-relaxed text-[#0F172A]">{complaint.formal_description}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
              <p className="text-xs font-semibold text-[#64748B]">Public Safety Impact</p>
              <p className="mt-1 text-xs sm:text-sm text-[#0F172A]">{complaint.public_safety_impact}</p>
            </div>
            <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
              <p className="text-xs font-semibold text-[#64748B]">Action Required</p>
              <p className="mt-1 text-xs sm:text-sm text-[#0F172A]">{complaint.action_required}</p>
            </div>
          </div>

          {complaint.authority_portal_url ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3">
              <span className="text-xs text-[#64748B]">Official Authority Website</span>
              <a
                href={complaint.authority_portal_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#2563EB] hover:underline"
              >
                Open {complaint.authority_name} Portal
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </div>
          ) : null}
        </section>
      </div>

      {/* Retry or Portal Handoff Actions */}
      {complaint.status === "Submission Failed" ? (
        <section className="rounded-3xl border border-rose-200 bg-rose-50/70 p-5 shadow-xs space-y-3">
          <h3 className="text-sm sm:text-base font-bold text-[#0F172A]">Automatic Submission Failed</h3>
          <p className="text-xs sm:text-sm text-rose-900">{complaint.submission_result.message}</p>
          <Button
            type="button"
            variant="primary"
            size="md"
            loading={retrying}
            onClick={() => void handleRetrySubmission()}
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            Retry Authority Submission
          </Button>
        </section>
      ) : null}

      {complaint.status === "Awaiting Citizen Action" ? (
        <section className="rounded-3xl border border-amber-200 bg-amber-50/80 p-5 shadow-xs space-y-4">
          <div>
            <h3 className="text-base font-bold text-[#0F172A]">Complete Manual Portal Filing</h3>
            <p className="mt-1 text-xs sm:text-sm text-amber-950">
              {complaint.handoff_instructions ||
                "Submit this issue directly on the official portal above, then optionally save your portal docket reference here for personal record keeping."}
            </p>
          </div>
          <form onSubmit={(e) => void handleRecordCitizenRef(e)} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              type="text"
              placeholder="Portal Docket / Reference ID"
              value={citizenRefInput}
              onChange={(e) => setCitizenRefInput(e.target.value)}
              className="rounded-xl border border-amber-200 bg-white px-3.5 py-2.5 text-xs sm:text-sm text-[#0F172A]"
            />
            <input
              type="text"
              placeholder="Optional note (date / portal office)"
              value={citizenNotes}
              onChange={(e) => setCitizenNotes(e.target.value)}
              className="rounded-xl border border-amber-200 bg-white px-3.5 py-2.5 text-xs sm:text-sm text-[#0F172A]"
            />
            <Button type="submit" variant="primary" size="md" loading={savingRef}>
              Save Portal Reference
            </Button>
          </form>
        </section>
      ) : null}

      {/* Timeline & Verified RAG Citations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-[#0F172A]">Complaint Timeline</h3>
          <ComplaintTimeline complaint={complaint} />
        </section>

        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h3 className="text-base font-bold text-[#0F172A]">Official Guidelines Used</h3>
          </div>
          {complaint.rag_sources.length > 0 ? (
            <ul className="space-y-2.5">
              {complaint.rag_sources.map((src, idx) => (
                <li key={`${src.source_name}-${idx}`} className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
                  <p className="font-semibold text-[#0F172A]">
                    {src.source_name}
                    {src.page ? ` • Page ${src.page}` : ""}
                  </p>
                  <p className="mt-1 text-[#64748B]">{src.snippet}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs sm:text-sm text-[#64748B]">
              No external official PDF snippets were attached for this complaint record.
            </p>
          )}
        </section>
      </div>

      {/* Citizen Resolution Verification */}
      {showResolutionPrompt ? (
        <section className="rounded-3xl border border-emerald-200 bg-emerald-50/50 p-5 sm:p-6 shadow-xs space-y-4">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[#059669]" aria-hidden="true" />
            <div>
              <h3 className="text-base font-bold text-[#0F172A]">
                The authority reports that this issue has been resolved.
              </h3>
              <p className="mt-1 text-xs sm:text-sm text-[#334155]">
                Has the problem actually been fixed? Your verification is stored separately and preserves official status if still unresolved.
              </p>
              {complaint.resolution_feedback?.status && complaint.resolution_feedback.status !== "not_checked" ? (
                <p className="mt-1.5 text-xs font-semibold text-[#0F172A]">
                  Current citizen verdict:{" "}
                  <span className="uppercase">{complaint.resolution_feedback.status.replace(/_/g, " ")}</span>
                  {complaint.resolution_feedback.comments ? ` — "${complaint.resolution_feedback.comments}"` : ""}
                </p>
              ) : null}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              type="text"
              placeholder="Optional site verification note..."
              value={feedbackComments}
              onChange={(e) => setFeedbackComments(e.target.value)}
              className="rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-xs text-[#0F172A]"
            />
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              aria-label="Upload follow-up photo"
              onChange={(e) => setFeedbackPhoto(e.target.files?.[0] || null)}
              className="rounded-xl border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs text-[#475569]"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="emerald"
              size="sm"
              loading={submittingFeedback}
              onClick={() => void handleResolutionFeedback("confirmed_resolved")}
            >
              Yes, resolved
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={submittingFeedback}
              onClick={() => void handleResolutionFeedback("still_unresolved")}
            >
              No, problem still exists
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              loading={submittingFeedback}
              onClick={() => void handleResolutionFeedback("not_checked")}
            >
              Not checked yet
            </Button>
          </div>
        </section>
      ) : null}

      {/* Email Evidence Excerpts (Matched by Tracking Agent) */}
      {tracking?.email_updates && tracking.email_updates.length > 0 ? (
        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <Mail className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h3 className="text-base font-bold text-[#0F172A]">Tracked Authority Email Updates</h3>
          </div>
          <div className="space-y-2.5">
            {tracking.email_updates.map((em, idx) => (
              <div key={em.id || `${em.gmail_message_id}-${idx}`} className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-[#0F172A]">{em.subject || "Email Update"}</span>
                  <div className="flex items-center gap-1.5">
                    {em.is_simulated_demo ? (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
                        Simulated Demo Email
                      </span>
                    ) : null}
                    {em.email_type ? (
                      <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-[#2563EB]">
                        {em.email_type.replace(/_/g, " ")}
                      </span>
                    ) : null}
                  </div>
                </div>
                {em.summary ? <p className="text-[#334155]">{em.summary}</p> : null}
                {em.evidence_quotes && em.evidence_quotes.length > 0 ? (
                  <blockquote className="border-l-2 border-slate-300 pl-2.5 italic text-[#64748B]">
                    "{em.evidence_quotes[0]}"
                  </blockquote>
                ) : null}
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {/* Follow-up Reminder (Citizen Confirmed) */}
      {complaint.status === "Submitted" || complaint.status === "Awaiting Citizen Action" ? (
        <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-3">
          <h3 className="text-sm font-bold text-[#0F172A]">Awaiting Authority Response — CivicX Reminder</h3>
          <form onSubmit={(e) => void handleFollowUp(e)} className="space-y-3">
            <label className="flex items-start gap-2 text-xs text-[#334155] cursor-pointer">
              <input
                type="checkbox"
                checked={followUpConfirmed}
                onChange={(e) => setFollowUpConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#2563EB]"
              />
              <span>I confirm I want to record a manual follow-up reminder (CivicX never auto-spams authorities).</span>
            </label>
            <div className="flex flex-col sm:flex-row gap-2.5">
              <input
                type="text"
                placeholder="Optional follow-up note..."
                value={followUpNote}
                onChange={(e) => setFollowUpNote(e.target.value)}
                className="flex-1 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2 text-xs text-[#0F172A]"
              />
              <Button type="submit" variant="outline" size="sm" disabled={!followUpConfirmed} loading={sendingFollowUp}>
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                Record Follow-up
              </Button>
            </div>
          </form>
        </section>
      ) : null}

      {/* Demo Simulation Controls (Strictly Demo Mode Only) */}
      {isDemoRecord && typeof apiClient.simulateDemoReply === "function" ? (
        <section className="rounded-3xl border border-amber-300 bg-amber-50/70 p-5 shadow-xs space-y-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-amber-900">
              Demo Mode Simulation Controls (Simulated Authority Reply via LangGraph)
            </p>
            <p className="mt-0.5 text-xs text-amber-900">
              Trigger a clearly labeled simulated authority email reply and watch the LangGraph agent extract status, official ticket IDs, and timelines automatically.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={simulatingStage === "acknowledgement"}
              disabled={simulatingStage !== null}
              onClick={() => void handleSimulateReply("acknowledgement")}
            >
              Simulate Acknowledgement
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={simulatingStage === "work_started"}
              disabled={simulatingStage !== null}
              onClick={() => void handleSimulateReply("work_started")}
            >
              Simulate Work Started (45%)
            </Button>
            <Button
              type="button"
              variant="emerald"
              size="sm"
              loading={simulatingStage === "resolution"}
              disabled={simulatingStage !== null}
              onClick={() => void handleSimulateReply("resolution")}
            >
              Simulate Authority Resolution
            </Button>
          </div>
        </section>
      ) : null}
    </div>
  );
};

export default ComplaintDetailPage;
