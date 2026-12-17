import React, { useState } from "react";
import { AlertTriangle, BookOpen, ChevronDown, ChevronUp, Edit3, ExternalLink, MapPin, Save } from "lucide-react";
import type { CanonicalIssueSummary, PreparedComplaintDraft, UpdateDraftPayload } from "../../types/api";
import { SeverityBadge } from "../StatusBadge";
import { Button } from "../shared/Button";

interface ComplaintEditorProps {
  draft: PreparedComplaintDraft;
  previewUrl: string | null;
  formalDescription: string;
  landmark: string;
  availableIssues?: CanonicalIssueSummary[];
  onChangeCategory?: (issueType: string) => Promise<void>;
  changingCategory?: boolean;
  onChangeDescription: (value: string) => void;
  onChangeLandmark: (value: string) => void;
  onSaveDraftUpdates: (payload: UpdateDraftPayload) => Promise<void>;
  savingUpdates: boolean;
}

export const ComplaintEditor: React.FC<ComplaintEditorProps> = ({
  draft,
  previewUrl,
  formalDescription,
  landmark,
  availableIssues = [],
  onChangeCategory,
  changingCategory = false,
  onChangeDescription,
  onChangeLandmark,
  onSaveDraftUpdates,
  savingUpdates,
}) => {
  const [editingLocation, setEditingLocation] = useState(false);
  const [city, setCity] = useState(draft.location.city || "");
  const [stateName, setStateName] = useState(draft.location.state || "");
  const [address, setAddress] = useState(draft.location.formatted_address || "");
  const [showRag, setShowRag] = useState(true);

  const hasValidConfidence =
    typeof draft.confidence === "number" && Number.isFinite(draft.confidence) && draft.confidence > 0;
  const osmUrl =
    draft.location.osm_url ||
    `https://www.openstreetmap.org/?mlat=${draft.location.latitude.toFixed(6)}&mlon=${draft.location.longitude.toFixed(6)}#map=18/${draft.location.latitude.toFixed(6)}/${draft.location.longitude.toFixed(6)}`;
  const gmapsUrl =
    draft.location.google_maps_url ||
    `https://www.google.com/maps?q=${draft.location.latitude.toFixed(6)},${draft.location.longitude.toFixed(6)}`;

  const handleSaveLocation = async () => {
    await onSaveDraftUpdates({
      city: city.trim() || undefined,
      state: stateName.trim() || undefined,
      formatted_address: address.trim() || undefined,
    });
    setEditingLocation(false);
  };

  return (
    <div className="space-y-5">
      {draft.duplicate_warning?.has_similar_nearby ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs sm:text-sm text-amber-950"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
          <div>
            <p className="font-bold">Possible Nearby Similar Report</p>
            <p className="mt-0.5">{draft.duplicate_warning.warning_message}</p>
          </div>
        </div>
      ) : null}

      {/* AI Detection Summary + Photo */}
      <section
        aria-label="AI civic issue detection summary"
        className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs"
      >
        <div className="grid grid-cols-1 md:grid-cols-[240px_1fr] gap-5">
          {previewUrl ? (
            <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-slate-100">
              <img
                src={previewUrl}
                alt={draft.issue_label}
                className="h-52 md:h-full max-h-[240px] w-full object-cover"
              />
            </div>
          ) : null}

          <div className="space-y-3 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <SeverityBadge severity={draft.severity} />
              <span className="rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-0.5 text-xs font-medium text-[#64748B]">
                {draft.sector_label}
              </span>
              {hasValidConfidence ? (
                <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-[#059669]">
                  Model Score: {Math.round(draft.confidence! * 100)}%
                </span>
              ) : null}
              {draft.ai_fallback_mode ? (
                <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                  Manual Fallback Mode
                </span>
              ) : null}
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-[#64748B]">Detected Issue</p>
              <h2 className="text-lg sm:text-xl font-bold text-[#0F172A]">{draft.issue_label}</h2>
              {draft.safety_concern ? (
                <p className="mt-1 text-xs font-medium text-amber-800">Safety concern: {draft.safety_concern}</p>
              ) : null}
              {draft.ai_needs_more_info && draft.ai_additional_info_prompt ? (
                <p className="mt-1 rounded-xl bg-blue-50 px-3 py-1.5 text-xs text-blue-900">
                  AI note: {draft.ai_additional_info_prompt}
                </p>
              ) : null}
            </div>

            {onChangeCategory && availableIssues.length > 0 ? (
              <div>
                <label htmlFor="correct-issue-category" className="block text-[11px] font-semibold text-[#64748B] mb-1">
                  Correct Issue Category (if AI misclassified):
                </label>
                <select
                  id="correct-issue-category"
                  value={draft.issue_type}
                  disabled={changingCategory}
                  onChange={(e) => void onChangeCategory(e.target.value)}
                  className="w-full sm:w-auto max-w-full rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-xs font-medium text-[#0F172A]"
                >
                  {availableIssues.map((iss) => (
                    <option key={iss.id} value={iss.id}>
                      {iss.label} ({iss.sector.replace(/_/g, " ")})
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            {draft.visual_evidence.length > 0 ? (
              <div>
                <p className="text-xs font-semibold text-[#64748B] mb-1.5">Visual Evidence Observed</p>
                <div className="flex flex-wrap gap-1.5">
                  {draft.visual_evidence.map((item) => (
                    <span
                      key={item}
                      className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-xs text-[#0F172A]"
                    >
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Detected Location + optional manual address adjustment */}
            <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs sm:text-sm space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2 min-w-0">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="font-semibold text-[#0F172A] break-words">
                      {draft.location.formatted_address || "Coordinates captured"}
                    </p>
                    <p className="mt-0.5 text-[11px] font-mono text-[#64748B]">
                      {draft.location.latitude.toFixed(6)}, {draft.location.longitude.toFixed(6)}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-3 text-[11px]">
                      <a
                        href={osmUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
                      >
                        View on OpenStreetMap
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                      <a
                        href={gmapsUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-[#475569] hover:underline"
                      >
                        Google Maps Pin
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                      {draft.location.device_latitude &&
                      draft.location.location_source === "manual" ? (
                        <span className="text-amber-700 font-medium">
                          (Manual issue location overrides device GPS)
                        </span>
                      ) : null}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setEditingLocation((prev) => !prev)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-[#2563EB] hover:bg-blue-50"
                >
                  <Edit3 className="h-3 w-3" aria-hidden="true" />
                  {editingLocation ? "Cancel" : "Refine"}
                </button>
              </div>

              {editingLocation ? (
                <div className="space-y-2.5 border-t border-slate-200 pt-2.5">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="draft-city" className="block text-[11px] font-semibold text-[#0F172A] mb-1">
                        City / Town
                      </label>
                      <input
                        id="draft-city"
                        type="text"
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                      />
                    </div>
                    <div>
                      <label htmlFor="draft-state" className="block text-[11px] font-semibold text-[#0F172A] mb-1">
                        State
                      </label>
                      <input
                        id="draft-state"
                        type="text"
                        value={stateName}
                        onChange={(e) => setStateName(e.target.value)}
                        className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                      />
                    </div>
                  </div>
                  <div>
                    <label htmlFor="draft-address" className="block text-[11px] font-semibold text-[#0F172A] mb-1">
                      Street / Locality Address
                    </label>
                    <input
                      id="draft-address"
                      type="text"
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                      className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                    />
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    loading={savingUpdates}
                    onClick={() => void handleSaveLocation()}
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    Update Issue Location
                  </Button>
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </section>

      {/* Editable Generated Formal Complaint */}
      <section
        aria-label="Generated formal complaint details"
        className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
      >
        <div>
          <h3 className="text-base sm:text-lg font-bold text-[#0F172A]">Generated Formal Complaint</h3>
          <p className="text-xs text-[#64748B]">
            Review and optionally refine the description or nearest landmark before confirming submission.
          </p>
        </div>

        <div>
          <label htmlFor="formal-description" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
            Complaint Description
          </label>
          <textarea
            id="formal-description"
            rows={4}
            value={formalDescription}
            onChange={(e) => onChangeDescription(e.target.value)}
            className="w-full rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 text-sm leading-relaxed text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <p className="text-xs font-semibold text-[#64748B]">Public Safety Impact</p>
            <p className="mt-1 text-xs sm:text-sm text-[#0F172A]">{draft.public_safety_impact}</p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <p className="text-xs font-semibold text-[#64748B]">Action Required</p>
            <p className="mt-1 text-xs sm:text-sm text-[#0F172A]">{draft.action_required}</p>
          </div>
        </div>

        <div>
          <label htmlFor="suggested-landmark" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
            Nearest Landmark
          </label>
          <input
            id="suggested-landmark"
            type="text"
            value={landmark}
            onChange={(e) => onChangeLandmark(e.target.value)}
            placeholder="Nearest junction, shop, school, or recognizable landmark"
            className="w-full rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
          />
        </div>

        {/* RAG Documentation Citations */}
        <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3">
          <button
            type="button"
            onClick={() => setShowRag((prev) => !prev)}
            className="flex w-full items-center justify-between text-left"
          >
            <span className="inline-flex items-center gap-2 text-xs font-semibold text-[#0F172A]">
              <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              Official Reference Guidelines ({draft.rag_sources.length})
            </span>
            {showRag ? (
              <ChevronUp className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
            )}
          </button>

          {showRag ? (
            <div className="mt-3 space-y-2 border-t border-slate-200/80 pt-3">
              {draft.rag_sources.length > 0 ? (
                draft.rag_sources.map((src, idx) => (
                  <div
                    key={`${src.source_name}-${idx}`}
                    className="rounded-xl border border-[#E2E8F0] bg-white p-3 text-xs"
                  >
                    <p className="font-semibold text-[#0F172A]">
                      {src.source_name}
                      {src.page ? ` • Page ${src.page}` : ""}
                    </p>
                    <p className="mt-1 text-[#64748B] line-clamp-2">{src.snippet}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-[#64748B]">
                  No indexed PDF documentation snippet matched this authority directly (status: {draft.rag_status}).
                </p>
              )}
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
};
