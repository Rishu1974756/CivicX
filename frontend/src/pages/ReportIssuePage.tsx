import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowLeft, Sparkles } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import {
  AIProcessing,
  AuthorityCard,
  CameraCapture,
  ComplaintEditor,
  ImagePreview,
  LocationCard,
  ReportStepper,
  SubmissionConfirmation,
  SubmissionResult,
  type GpsStateValue,
  type ReportStepKey,
} from "../components/reporting";
import { Button } from "../components/shared";
import { useAuth } from "../context/AuthContext";
import { useCitizenShell } from "../context/CitizenShellContext";
import type {
  AnalyzeProgressEvent,
  CanonicalIssueSummary,
  ComplaintRecord,
  GmailConnectionStatus,
  PreparedComplaintDraft,
  UpdateDraftPayload,
} from "../types/api";

type FlowStage = "capture" | "analyzing" | "preview" | "submitting" | "result";

function mapStageToStep(stage: FlowStage): ReportStepKey {
  if (stage === "capture") return "capture";
  if (stage === "analyzing") return "analyze";
  if (stage === "preview") return "review";
  return "submit";
}

/**
 * Core step-by-step civic issue reporting workflow:
 * Capture -> AI Analysis + GPS + Authority Resolution -> Citizen Confirmation -> Government Result.
 */
export const ReportIssuePage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const { setHideMobileBottomNav } = useCitizenShell();
  const initialMode = searchParams.get("mode") === "upload" ? "upload" : "camera";

  const [stage, setStage] = useState<FlowStage>("capture");
  const [cameraStreamOpen, setCameraStreamOpen] = useState(false);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const [gps, setGps] = useState<GpsStateValue>({
    status: "idle",
    latitude: "",
    longitude: "",
    accuracy: null,
    errorMessage: null,
    isManualOverride: false,
  });

  const [deviceGps, setDeviceGps] = useState<{ latitude: string; longitude: string; accuracy: number | null } | null>(null);
  const [draft, setDraft] = useState<PreparedComplaintDraft | null>(null);
  const [formalDescription, setFormalDescription] = useState("");
  const [landmark, setLandmark] = useState("");
  const [dirtyEdited, setDirtyEdited] = useState(false);
  const [savingDraftUpdates, setSavingDraftUpdates] = useState(false);

  const [availableIssues, setAvailableIssues] = useState<CanonicalIssueSummary[]>([]);
  const [changingCategory, setChangingCategory] = useState(false);
  const [language, setLanguage] = useState("en");
  const [sharePersonalInfo, setSharePersonalInfo] = useState(true);
  const [locationConfirmed, setLocationConfirmed] = useState(true);
  const [manualFallbackMode, setManualFallbackMode] = useState(false);
  const [manualIssueType, setManualIssueType] = useState("garbage_dump");
  const [manualDescription, setManualDescription] = useState("");
  const [manualAddress, setManualAddress] = useState("");

  const [switchingAuthorityId, setSwitchingAuthorityId] = useState<string | null>(null);
  const [discarding, setDiscarding] = useState(false);
  const [resultRecord, setResultRecord] = useState<ComplaintRecord | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);
  const [analysisProgress, setAnalysisProgress] = useState<Record<string, AnalyzeProgressEvent>>({});
  const [gmailStatus, setGmailStatus] = useState<GmailConnectionStatus | null>(null);
  const [connectingGmail, setConnectingGmail] = useState(false);

  const analyzeLockRef = useRef(false);
  const confirmLockRef = useRef(false);

  // Hide mobile bottom navigation during focused camera/review/processing screens
  useEffect(() => {
    const shouldHide =
      cameraStreamOpen || stage === "analyzing" || stage === "preview" || stage === "submitting";
    setHideMobileBottomNav(shouldHide);
    return () => setHideMobileBottomNav(false);
  }, [cameraStreamOpen, setHideMobileBottomNav, stage]);

  useEffect(() => {
    if (typeof apiClient.getGmailStatus !== "function") return;
    apiClient
      .getGmailStatus()
      .then((res) => setGmailStatus(res))
      .catch(() => {});
  }, []);

  useEffect(() => {
    const gmailParam = searchParams.get("gmail");
    const gmailMsg = searchParams.get("message");
    if (gmailParam === "connected" && typeof apiClient.getGmailStatus === "function") {
      apiClient
        .getGmailStatus()
        .then((res) => setGmailStatus(res))
        .catch(() => {});
    } else if ((gmailParam === "denied" || gmailParam === "error") && gmailMsg) {
      setPageError(gmailMsg);
    }

    const savedRaw = sessionStorage.getItem("civicx_pending_report_draft");
    if (savedRaw && gmailParam) {
      try {
        const parsed = JSON.parse(savedRaw) as {
          draft?: PreparedComplaintDraft;
          formalDescription?: string;
          landmark?: string;
          sharePersonalInfo?: boolean;
          locationConfirmed?: boolean;
        };
        if (parsed.draft && parsed.draft.analysis_id) {
          setDraft(parsed.draft);
          setFormalDescription(parsed.formalDescription || parsed.draft.formal_description || "");
          setLandmark(parsed.landmark || parsed.draft.suggested_landmark || "");
          if (typeof parsed.sharePersonalInfo === "boolean") setSharePersonalInfo(parsed.sharePersonalInfo);
          if (typeof parsed.locationConfirmed === "boolean") setLocationConfirmed(parsed.locationConfirmed);
          setStage("preview");
        }
      } catch {
        // ignore corrupted pending draft
      } finally {
        sessionStorage.removeItem("civicx_pending_report_draft");
      }
    }
  }, [searchParams]);

  const handleConnectGmailFromReport = async () => {
    if (typeof apiClient.getGmailAuthUrl !== "function") return;
    setConnectingGmail(true);
    setPageError(null);
    try {
      if (draft) {
        sessionStorage.setItem(
          "civicx_pending_report_draft",
          JSON.stringify({ draft, formalDescription, landmark, sharePersonalInfo, locationConfirmed }),
        );
      }
      const { authorization_url } = await apiClient.getGmailAuthUrl("/report");
      window.location.href = authorization_url;
    } catch (err) {
      setPageError(err instanceof ApiError ? err.message : "Could not start Gmail authorization.");
      setConnectingGmail(false);
    }
  };

  useEffect(() => {
    if (typeof apiClient.listSectors !== "function") return;
    apiClient
      .listSectors()
      .then((res) => {
        if (Array.isArray(res?.issues)) {
          setAvailableIssues(res.issues);
        }
      })
      .catch(() => {
        // Optional issue taxonomy list for category correction
      });
  }, []);

  const acquireGps = useCallback(() => {
    if (!navigator.geolocation) {
      setGps((prev) => ({
        ...prev,
        status: "error",
        errorMessage: "Geolocation is unavailable in this browser.",
      }));
      return;
    }

    setGps((prev) => ({ ...prev, status: "acquiring", errorMessage: null }));
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const latStr = pos.coords.latitude.toFixed(6);
        const lonStr = pos.coords.longitude.toFixed(6);
        const acc = pos.coords.accuracy ?? null;
        setDeviceGps({ latitude: latStr, longitude: lonStr, accuracy: acc });
        setGps({
          status: "acquired",
          latitude: latStr,
          longitude: lonStr,
          accuracy: acc,
          errorMessage: null,
          isManualOverride: false,
        });
      },
      (err) => {
        setGps((prev) => ({
          ...prev,
          status: "error",
          errorMessage: err.message || "Unable to acquire GPS coordinates.",
        }));
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  }, []);

  useEffect(() => {
    acquireGps();
  }, [acquireGps]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelected = (file: File) => {
    setPageError(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleRemoveImage = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
  };

  const handleCoordinatesChange = (lat: string, lon: string, isManual: boolean) => {
    const latNum = Number(lat);
    const lonNum = Number(lon);
    const valid = lat.trim() !== "" && lon.trim() !== "" && !Number.isNaN(latNum) && !Number.isNaN(lonNum);
    setGps((prev) => ({
      ...prev,
      status: valid ? "acquired" : prev.status === "error" ? "error" : "idle",
      latitude: lat,
      longitude: lon,
      accuracy: isManual ? null : prev.accuracy,
      isManualOverride: isManual,
      errorMessage: valid ? null : prev.errorMessage,
    }));
  };

  const handleAnalyze = async () => {
    if (analyzeLockRef.current) return;
    setPageError(null);
    if (!selectedFile) {
      setPageError("Please capture or upload an issue photo first.");
      return;
    }
    const lat = Number(gps.latitude);
    const lon = Number(gps.longitude);
    if (!gps.latitude.trim() || !gps.longitude.trim() || Number.isNaN(lat) || Number.isNaN(lon)) {
      setPageError("Valid latitude and longitude coordinates are required before analysis.");
      return;
    }

    const formData = new FormData();
    formData.append("image", selectedFile);
    formData.append("latitude", String(lat));
    formData.append("longitude", String(lon));
    formData.append("location_source", gps.isManualOverride ? "manual" : "device_gps");
    formData.append("language", language);
    if (gps.accuracy !== null && !gps.isManualOverride) {
      formData.append("gps_accuracy", String(gps.accuracy));
    }
    if (deviceGps) {
      formData.append("device_latitude", deviceGps.latitude);
      formData.append("device_longitude", deviceGps.longitude);
      if (deviceGps.accuracy !== null) {
        formData.append("device_accuracy", String(deviceGps.accuracy));
      }
    }
    if (manualFallbackMode) {
      formData.append("manual_issue_type", manualIssueType);
      if (manualDescription.trim()) formData.append("manual_description", manualDescription.trim());
      if (manualAddress.trim()) formData.append("manual_address", manualAddress.trim());
    }

    analyzeLockRef.current = true;
    setAnalysisProgress({});
    setStage("analyzing");
    try {
      const prepared = await apiClient.analyzeComplaint(formData, (evt) => {
        setAnalysisProgress((prev) => ({
          ...prev,
          [evt.stage]: evt,
        }));
      });
      setDraft(prepared);
      setFormalDescription(prepared.formal_description);
      setLandmark(prepared.suggested_landmark || "");
      setDirtyEdited(false);
      setManualFallbackMode(false);
      setStage("preview");
    } catch (err) {
      setPageError(
        err instanceof ApiError
          ? err.message
          : "Analysis failed. Please check the photo shows a recognizable public issue and try again.",
      );
      setStage("capture");
    } finally {
      analyzeLockRef.current = false;
    }
  };

  const handleSaveDraftLocation = async (payload: UpdateDraftPayload) => {
    if (!draft) return;
    setSavingDraftUpdates(true);
    setPageError(null);
    try {
      const updated = await apiClient.updateDraft(draft.analysis_id, payload);
      setDraft(updated);
      setDirtyEdited(true);
    } catch (err) {
      setPageError(err instanceof ApiError ? err.message : "Could not update location details.");
    } finally {
      setSavingDraftUpdates(false);
    }
  };

  const handleChangeCategory = async (issueType: string) => {
    if (!draft || typeof apiClient.changeDraftCategory !== "function") return;
    setChangingCategory(true);
    setPageError(null);
    try {
      const updated = await apiClient.changeDraftCategory(draft.analysis_id, issueType);
      setDraft(updated);
      setFormalDescription(updated.formal_description);
      setLandmark(updated.suggested_landmark || "");
      setDirtyEdited(false);
    } catch (err) {
      setPageError(err instanceof ApiError ? err.message : "Failed to update issue category.");
    } finally {
      setChangingCategory(false);
    }
  };

  const handleReselectAuthority = async (authorityId: string, roadOwnership?: string) => {
    if (!draft) return;
    let targetId = authorityId;
    if (roadOwnership === "national_highway") {
      const nhai = draft.eligible_authorities.find((a) => a.authority_id === "nhai_highways");
      if (nhai) targetId = nhai.authority_id;
    } else if (roadOwnership === "municipal") {
      const municipal = draft.eligible_authorities.find(
        (a) => a.authority_id !== "nhai_highways" && (a.level === "municipal" || a.level === "state"),
      );
      if (municipal) targetId = municipal.authority_id;
    }

    setSwitchingAuthorityId(targetId);
    setPageError(null);
    try {
      const updated = await apiClient.reselectAuthority(draft.analysis_id, targetId, roadOwnership);
      setDraft(updated);
      setFormalDescription(updated.formal_description);
      setLandmark(updated.suggested_landmark || "");
      setDirtyEdited(false);
    } catch (err) {
      setPageError(err instanceof ApiError ? err.message : "Failed to switch target authority.");
    } finally {
      setSwitchingAuthorityId(null);
    }
  };

  const handleDiscardDraft = async () => {
    setPageError(null);
    if (draft) {
      setDiscarding(true);
      try {
        await apiClient.discardDraft(draft.analysis_id);
      } catch {
        // Ignore cleanup network errors
      } finally {
        setDiscarding(false);
      }
    }
    setDraft(null);
    handleRemoveImage();
    setStage("capture");
  };

  const handleConfirmSubmit = async () => {
    if (!draft || confirmLockRef.current) return;
    if (!locationConfirmed) {
      setPageError("Please confirm that the photograph matches the reported location before submitting.");
      return;
    }
    confirmLockRef.current = true;
    setPageError(null);
    setStage("submitting");

    try {
      if (dirtyEdited) {
        await apiClient.updateDraft(draft.analysis_id, {
          formal_description: formalDescription.trim() || undefined,
          suggested_landmark: landmark.trim() || undefined,
        });
      }
      const created = await apiClient.confirmComplaint({
        analysis_id: draft.analysis_id,
        authority_id: draft.authority_id,
        formal_description_override: formalDescription.trim() || undefined,
        landmark_override: landmark.trim() || undefined,
        idempotency_key: `civicx-${draft.analysis_id}-${draft.authority_id}`,
        confirmed: true,
        share_personal_info: sharePersonalInfo,
        share_public_image: true,
        location_confirmed: locationConfirmed,
      });
      setResultRecord(created);
      setStage("result");
    } catch (err) {
      setPageError(err instanceof ApiError ? err.message : "Submission failed before completion.");
      setStage("preview");
    } finally {
      confirmLockRef.current = false;
    }
  };

  const handleStartAnother = () => {
    setDraft(null);
    setResultRecord(null);
    setPageError(null);
    setDirtyEdited(false);
    setSharePersonalInfo(true);
    setLocationConfirmed(true);
    handleRemoveImage();
    setStage("capture");
    acquireGps();
  };

  const canAnalyze = Boolean(selectedFile && gps.latitude.trim() && gps.longitude.trim());

  return (
    <div className="space-y-5 max-w-4xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">
            Report a Civic Problem
          </h2>
          <p className="text-xs sm:text-sm text-[#64748B]">
            Show the public issue clearly, confirm the prepared complaint, and let CivicX route it.
          </p>
        </div>
        {stage === "preview" ? (
          <Button type="button" variant="ghost" size="sm" onClick={() => void handleDiscardDraft()}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Change Photo
          </Button>
        ) : null}
      </div>

      <ReportStepper currentStep={mapStageToStep(stage)} />

      {pageError ? (
        <div
          role="alert"
          className="space-y-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs sm:text-sm text-rose-800"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" aria-hidden="true" />
            <span>{pageError}</span>
          </div>
          {stage === "capture" && !manualFallbackMode ? (
            <button
              type="button"
              onClick={() => setManualFallbackMode(true)}
              className="text-xs font-semibold text-[#2563EB] underline hover:text-[#1D4ED8]"
            >
              AI/Location service unavailable? Prepare complaint manually instead
            </button>
          ) : null}
        </div>
      ) : null}

      {stage === "capture" ? (
        <div className="space-y-5">
          {previewUrl && selectedFile ? (
            <ImagePreview
              previewUrl={previewUrl}
              fileName={selectedFile.name}
              fileSizeBytes={selectedFile.size}
              onReplace={handleRemoveImage}
              onRemove={handleRemoveImage}
            />
          ) : (
            <CameraCapture
              initialMode={initialMode}
              onFileSelected={handleFileSelected}
              onCameraOpenChange={setCameraStreamOpen}
            />
          )}

          <LocationCard
            gps={gps}
            deviceGps={deviceGps}
            onRefreshGps={acquireGps}
            onChangeCoordinates={handleCoordinatesChange}
          />

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2E8F0] bg-white px-4 py-3 text-xs">
            <label htmlFor="report-language" className="font-semibold text-[#0F172A]">
              Complaint Drafting Language
            </label>
            <select
              id="report-language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-xs font-medium text-[#0F172A]"
            >
              <option value="en">English (Default)</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="te">Telugu (తెలుగు)</option>
              <option value="ta">Tamil (தமிழ்)</option>
              <option value="kn">Kannada (ಕನ್ನಡ)</option>
              <option value="mr">Marathi (मराठी)</option>
            </select>
          </div>

          {manualFallbackMode ? (
            <div className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs">
              <div className="flex items-center justify-between">
                <p className="font-bold text-amber-950">Manual Preparation Mode (AI Fallback)</p>
                <button
                  type="button"
                  onClick={() => setManualFallbackMode(false)}
                  className="font-semibold text-[#64748B] hover:text-[#0F172A]"
                >
                  Cancel Fallback
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="manual-issue-type" className="block font-semibold text-[#0F172A] mb-1">
                    Issue Category
                  </label>
                  <select
                    id="manual-issue-type"
                    value={manualIssueType}
                    onChange={(e) => setManualIssueType(e.target.value)}
                    className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                  >
                    {(availableIssues.length > 0
                      ? availableIssues
                      : [
                          { id: "garbage_dump", label: "Garbage Dump", sector: "garbage", description: "" },
                          { id: "road_pothole_damage", label: "Potholes or Road Surface Damage", sector: "roads", description: "" },
                          { id: "open_manhole_or_drain", label: "Open Manholes or Drains", sector: "drainage_sewerage", description: "" },
                          { id: "water_pipeline_leak", label: "Water Pipeline Leakage", sector: "water_supply", description: "" },
                        ]
                    ).map((iss) => (
                      <option key={iss.id} value={iss.id}>
                        {iss.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="manual-address" className="block font-semibold text-[#0F172A] mb-1">
                    Manual Address (if Nominatim is unreachable)
                  </label>
                  <input
                    id="manual-address"
                    type="text"
                    value={manualAddress}
                    onChange={(e) => setManualAddress(e.target.value)}
                    placeholder="Street, Locality, City, State"
                    className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="manual-desc" className="block font-semibold text-[#0F172A] mb-1">
                  Problem Summary
                </label>
                <textarea
                  id="manual-desc"
                  rows={2}
                  value={manualDescription}
                  onChange={(e) => setManualDescription(e.target.value)}
                  placeholder="Describe the civic issue observed at this spot..."
                  className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A]"
                />
              </div>
            </div>
          ) : null}

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-3xl border border-[#E2E8F0] bg-white p-5 shadow-xs">
            <p className="text-xs sm:text-sm text-[#64748B]">
              {canAnalyze
                ? "Photo and coordinates are ready for AI identification and official authority resolution."
                : "Provide an issue photograph and valid coordinates to continue."}
            </p>
            <Button
              type="button"
              variant="primary"
              size="lg"
              disabled={!canAnalyze || stage !== "capture"}
              onClick={() => void handleAnalyze()}
              className="w-full sm:w-auto shrink-0"
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Analyze Civic Issue
            </Button>
          </div>
        </div>
      ) : null}

      {stage === "analyzing" || stage === "submitting" ? (
        <AIProcessing
          previewUrl={previewUrl}
          mode={stage}
          authorityName={draft?.authority_name}
          stageProgress={stage === "analyzing" ? analysisProgress : undefined}
        />
      ) : null}

      {stage === "preview" && draft ? (
        <div className="space-y-5">
          <AuthorityCard
            draft={draft}
            switchingId={switchingAuthorityId}
            onReselectAuthority={(id, roadOwn) => void handleReselectAuthority(id, roadOwn)}
          />

          <ComplaintEditor
            draft={draft}
            previewUrl={previewUrl}
            formalDescription={formalDescription}
            landmark={landmark}
            availableIssues={availableIssues}
            onChangeCategory={handleChangeCategory}
            changingCategory={changingCategory}
            onChangeDescription={(v) => {
              setFormalDescription(v);
              setDirtyEdited(true);
            }}
            onChangeLandmark={(v) => {
              setLandmark(v);
              setDirtyEdited(true);
            }}
            onSaveDraftUpdates={handleSaveDraftLocation}
            savingUpdates={savingDraftUpdates}
          />

          <SubmissionConfirmation
            draft={draft}
            user={user}
            gmailStatus={gmailStatus}
            connectingGmail={connectingGmail}
            onConnectGmail={() => void handleConnectGmailFromReport()}
            dirtyEdited={dirtyEdited}
            submitting={false}
            discarding={discarding}
            sharePersonalInfo={sharePersonalInfo}
            onChangeSharePersonalInfo={setSharePersonalInfo}
            locationConfirmed={locationConfirmed}
            onChangeLocationConfirmed={setLocationConfirmed}
            onConfirmSubmit={() => void handleConfirmSubmit()}
            onDiscard={() => void handleDiscardDraft()}
          />
        </div>
      ) : null}

      {stage === "result" && resultRecord ? (
        <SubmissionResult complaint={resultRecord} onStartAnother={handleStartAnother} />
      ) : null}
    </div>
  );
};

export default ReportIssuePage;
