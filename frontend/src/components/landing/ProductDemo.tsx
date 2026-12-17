import { useEffect, useState } from "react";
import {
  Building2,
  Camera,
  CheckCircle2,
  FileText,
  MapPin,
  Pause,
  Play,
  RotateCcw,
  ScanEye,
  Send,
  Sparkles,
} from "lucide-react";
import roadDemoPhoto from "../../assets/civic-road-demo.jpg";

interface DemoStage {
  id: string;
  label: string;
  chipTitle: string;
  summary: string;
}

const DEMO_STAGES: readonly DemoStage[] = [
  {
    id: "capture",
    label: "1. Capture",
    chipTitle: "Photo Captured",
    summary: "Real street photo loaded in device camera",
  },
  {
    id: "scan",
    label: "2. AI Scan",
    chipTitle: "AI Issue Detected",
    summary: "Road Damage & Pothole detected (96% confidence)",
  },
  {
    id: "gps",
    label: "3. Location",
    chipTitle: "Location Captured",
    summary: "16.501066, 80.672676 • MG Road, Vijayawada",
  },
  {
    id: "authority",
    label: "4. Authority",
    chipTitle: "Authority Identified",
    summary: "Matched AP CDMA / Puraseva + RAG guidelines",
  },
  {
    id: "confirm",
    label: "5. Confirm",
    chipTitle: "Complaint Prepared",
    summary: "Structured complaint ready for citizen review",
  },
  {
    id: "submit",
    label: "6. Result",
    chipTitle: "Tracking Ready",
    summary: "Official submission / portal handoff packaged",
  },
];

/**
 * Interactive multi-stage smartphone mockup illustrating the end-to-end CivicX workflow.
 * All records shown inside this component are strictly illustrative demonstration states.
 */
export function ProductDemo() {
  const [stageIndex, setStageIndex] = useState(0);
  const [playing, setPlaying] = useState(() => {
    if (typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return false;
    }
    return true;
  });

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setStageIndex((prev) => (prev + 1) % DEMO_STAGES.length);
    }, 2900);
    return () => window.clearInterval(timer);
  }, [playing]);

  const current = DEMO_STAGES[stageIndex];

  const handleReplay = () => {
    setStageIndex(0);
    setPlaying(true);
  };

  return (
    <div className="relative mx-auto flex w-full max-w-[460px] flex-col items-center lg:max-w-[532px]">
      {/* Subtle atmospheric radial glow behind device */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-1/2 top-1/2 h-[380px] w-[380px] -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(37,99,235,0.14) 0%, rgba(5,150,105,0.10) 48%, transparent 72%)",
        }}
      />

      {/* Floating context badges placed cleanly outside the smartphone bezel on wide screens */}
      <div
        aria-hidden="true"
        className={`animate-float-gentle pointer-events-none absolute -left-6 top-12 z-20 hidden items-center gap-1.5 rounded-xl border bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold shadow-lg backdrop-blur transition-all duration-300 xl:flex ${
          stageIndex >= 1 ? "border-[#2563EB]/30 text-[#0F172A] opacity-100" : "border-[#E2E8F0] text-[#64748B] opacity-80"
        }`}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-md bg-[#2563EB]/10 text-[#2563EB]">
          <ScanEye className="h-3 w-3" />
        </span>
        <span>AI Issue Detected</span>
      </div>

      <div
        aria-hidden="true"
        className={`pointer-events-none absolute -right-6 top-28 z-20 hidden items-center gap-1.5 rounded-xl border bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold shadow-lg backdrop-blur transition-all duration-300 xl:flex ${
          stageIndex >= 2 ? "border-[#059669]/35 text-[#0F172A] opacity-100" : "border-[#E2E8F0] text-[#64748B] opacity-80"
        }`}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-md bg-[#059669]/10 text-[#059669]">
          <MapPin className="h-3 w-3" />
        </span>
        <span>Location Captured</span>
      </div>

      <div
        aria-hidden="true"
        className={`pointer-events-none absolute -left-7 bottom-40 z-20 hidden items-center gap-1.5 rounded-xl border bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold shadow-lg backdrop-blur transition-all duration-300 xl:flex ${
          stageIndex >= 3 ? "border-[#2563EB]/30 text-[#0F172A] opacity-100" : "border-[#E2E8F0] text-[#64748B] opacity-80"
        }`}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-md bg-[#2563EB]/10 text-[#2563EB]">
          <Building2 className="h-3 w-3" />
        </span>
        <span>Authority Identified</span>
      </div>

      <div
        aria-hidden="true"
        className={`animate-float-gentle pointer-events-none absolute -right-7 bottom-24 z-20 hidden items-center gap-1.5 rounded-xl border bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold shadow-lg backdrop-blur transition-all duration-300 xl:flex ${
          stageIndex >= 4 ? "border-[#059669]/35 text-[#0F172A] opacity-100" : "border-[#E2E8F0] text-[#64748B] opacity-80"
        }`}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-md bg-[#059669]/10 text-[#059669]">
          <FileText className="h-3 w-3" />
        </span>
        <span>Complaint Prepared</span>
      </div>

      {/* Smartphone Frame built cleanly in React + CSS */}
      <div
        aria-label="Interactive CivicX smartphone demonstration"
        className="relative z-10 w-full max-w-[276px] sm:max-w-[280px] rounded-[38px] border-[7px] border-[#0F172A] bg-white shadow-[0_28px_65px_-16px_rgba(15,23,42,0.28)] overflow-hidden"
      >
        {/* Phone Top Status Bar & Dynamic Island */}
        <div className="flex items-center justify-between bg-[#0F172A] px-5 pt-2 pb-2 text-[10px] font-semibold text-slate-200">
          <span>9:41</span>
          <span className="h-3.5 w-20 rounded-full bg-black/80 ring-1 ring-white/10" aria-hidden="true" />
          <span>5G</span>
        </div>

        {/* App Subheader */}
        <div className="flex items-center justify-between border-b border-[#E2E8F0] bg-white px-4 py-2.5">
          <div className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#059669]" aria-hidden="true" />
            <span className="text-xs font-bold text-[#0F172A]">CivicX Reporter</span>
          </div>
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-[#64748B]">
            Product Demo
          </span>
        </div>

        {/* Dynamic Screen Viewport */}
        <div className="bg-[#F8FAFC] p-3.5 space-y-3 min-h-[388px] flex flex-col justify-between">
          <div className="space-y-3">
            {/* Photo Viewport with AI Scan Overlay */}
            <div className="relative overflow-hidden rounded-2xl border border-[#E2E8F0] bg-slate-900">
              <img
                src={roadDemoPhoto}
                alt="Damaged asphalt road pothole example used in CivicX interactive demo"
                className="h-40 w-full object-cover"
              />

              {/* Camera Framing Brackets on Capture Stage */}
              {stageIndex === 0 && (
                <div className="absolute inset-2 border-2 border-dashed border-white/70 rounded-xl pointer-events-none flex items-end justify-between p-2">
                  <span className="rounded-md bg-black/65 px-2 py-0.5 text-[10px] font-medium text-white backdrop-blur-sm">
                    Camera Frame
                  </span>
                  <Camera className="h-4 w-4 text-white drop-shadow" aria-hidden="true" />
                </div>
              )}

              {/* Animated AI Scan Beam on Scan Stage */}
              {stageIndex === 1 && (
                <div className="absolute inset-0 bg-[#2563EB]/10 pointer-events-none">
                  <div className="animate-scan-sweep absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-transparent via-[#38BDF8] to-transparent shadow-[0_0_16px_3px_rgba(56,189,248,0.8)]" />
                  <div className="absolute bottom-2 left-2 rounded-lg bg-[#0F172A]/85 px-2.5 py-1 text-[10px] font-semibold text-white backdrop-blur-sm">
                    Scanning hazard pixels...
                  </div>
                </div>
              )}

              {/* Detected Overlay Badge for Stage 2+ */}
              {stageIndex >= 2 && (
                <div className="absolute bottom-2 left-2 right-2 flex items-center justify-between rounded-xl bg-[#0F172A]/85 px-2.5 py-1.5 text-[10px] text-white backdrop-blur-sm">
                  <span className="font-semibold">Road Pothole Damage</span>
                  <span className="rounded bg-[#059669] px-1.5 py-0.5 font-bold">96% AI</span>
                </div>
              )}
            </div>

            {/* Stage-Driven Interactive Card Details */}
            {stageIndex === 0 && (
              <div className="rounded-2xl border border-[#E2E8F0] bg-white p-3 space-y-2">
                <div className="text-xs font-bold text-[#0F172A]">Step 1: Photo Evidence Ready</div>
                <p className="text-[11px] text-[#64748B] leading-relaxed">
                  No lengthy complaint forms required. CivicX inspects the image pixels and metadata directly.
                </p>
                <div className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 text-[10px] font-semibold text-[#0F172A]">
                  <Sparkles className="h-3 w-3 text-[#2563EB]" aria-hidden="true" />
                  Ready for AI Vision &amp; GPS
                </div>
              </div>
            )}

            {stageIndex === 1 && (
              <div className="rounded-2xl border border-[#2563EB]/25 bg-white p-3 space-y-2 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-[#0F172A]">AI Vision Classification</span>
                  <span className="rounded-full bg-[#2563EB]/10 px-2 py-0.5 text-[10px] font-bold text-[#2563EB]">
                    HIGH SEVERITY
                  </span>
                </div>
                <div className="rounded-xl bg-[#F8FAFC] p-2.5 text-[11px] text-[#0F172A] space-y-1">
                  <div>
                    <span className="text-[#64748B]">Sector:</span>{" "}
                    <strong>Road Damage &amp; Footpaths</strong>
                  </div>
                  <div>
                    <span className="text-[#64748B]">Visual Cue:</span> Exposed aggregate pothole near storm drain
                  </div>
                </div>
              </div>
            )}

            {stageIndex === 2 && (
              <div className="rounded-2xl border border-[#059669]/30 bg-white p-3 space-y-2 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-[#0F172A]">
                    <MapPin className="h-3.5 w-3.5 text-[#059669]" aria-hidden="true" />
                    GPS Coordinates Locked
                  </span>
                  <span className="text-[10px] font-semibold text-[#059669]">±18.0 m</span>
                </div>
                <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                  <div className="rounded-lg bg-[#F8FAFC] px-2 py-1.5">
                    <div className="text-[#64748B]">Latitude</div>
                    <div className="font-bold text-[#0F172A]">16.501066</div>
                  </div>
                  <div className="rounded-lg bg-[#F8FAFC] px-2 py-1.5">
                    <div className="text-[#64748B]">Longitude</div>
                    <div className="font-bold text-[#0F172A]">80.672676</div>
                  </div>
                </div>
                <div className="text-[11px] text-[#64748B] truncate">
                  MG Road, Vijayawada, Andhra Pradesh
                </div>
              </div>
            )}

            {stageIndex === 3 && (
              <div className="rounded-2xl border border-[#2563EB]/25 bg-white p-3 space-y-2 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[#0F172A]">Authority Resolved</span>
                  <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-[#059669]">
                    Portal Handoff
                  </span>
                </div>
                <div className="text-[11px] font-semibold text-[#2563EB]">
                  AP CDMA / Puraseva (AP Municipalities)
                </div>
                <p className="rounded-lg bg-[#F8FAFC] p-2 text-[10px] leading-relaxed text-[#64748B]">
                  &ldquo;Deep road pothole near drain grate along MG Road posing hazard to commuters. Category: AP_ENG_ROAD_01.&rdquo;
                </p>
              </div>
            )}

            {stageIndex === 4 && (
              <div className="rounded-2xl border border-amber-200 bg-white p-3 space-y-2.5 shadow-sm">
                <div className="text-xs font-bold text-[#0F172A]">Citizen Review &amp; Confirmation</div>
                <p className="text-[11px] text-[#64748B] leading-snug">
                  Verify the photo, address, and generated draft. Nothing is submitted without your approval.
                </p>
                <div className="grid grid-cols-2 gap-2 pt-0.5">
                  <div className="rounded-lg border border-[#E2E8F0] py-1.5 text-center text-[10px] font-semibold text-[#64748B]">
                    Retake / Edit
                  </div>
                  <div className="inline-flex items-center justify-center gap-1 rounded-lg bg-[#059669] py-1.5 text-center text-[10px] font-semibold text-white">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    Confirm Report
                  </div>
                </div>
              </div>
            )}

            {stageIndex === 5 && (
              <div className="rounded-2xl border border-[#059669]/35 bg-white p-3 space-y-2 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-[#059669]">
                    <Send className="h-3.5 w-3.5" aria-hidden="true" />
                    Prepared &amp; Tracked
                  </span>
                  <span className="text-[10px] font-medium text-[#64748B]">Demo Status</span>
                </div>
                <div className="flex items-center justify-between text-[10px] font-semibold pt-1">
                  <span className="text-[#059669]">Prepared</span>
                  <span className="h-0.5 flex-1 mx-1 bg-[#059669]" />
                  <span className="text-[#2563EB]">Portal Ready</span>
                  <span className="h-0.5 flex-1 mx-1 bg-[#E2E8F0]" />
                  <span className="text-[#64748B]">Resolved</span>
                </div>
                <p className="text-[10px] text-[#64748B]">
                  Illustrative workflow preview. Live status sync runs when an authority API supports tracking.
                </p>
              </div>
            )}
          </div>

          {/* Interactive Stage Switcher & Controls inside Footer */}
          <div className="border-t border-[#E2E8F0] pt-2.5 space-y-2">
            <div className="flex items-center justify-between gap-2 text-[10px]">
              <span className="font-semibold text-[#0F172A] truncate">{current.summary}</span>
              <div className="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  onClick={() => setPlaying((prev) => !prev)}
                  aria-label={playing ? "Pause demonstration" : "Play demonstration"}
                  className="rounded-md border border-[#E2E8F0] bg-white p-1 text-[#64748B] hover:text-[#0F172A]"
                >
                  {playing ? <Pause className="h-3 w-3" aria-hidden="true" /> : <Play className="h-3 w-3" aria-hidden="true" />}
                </button>
                <button
                  type="button"
                  onClick={handleReplay}
                  aria-label="Replay demonstration"
                  className="inline-flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-1.5 py-1 font-semibold text-[#2563EB] hover:bg-blue-50"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  <span>Replay</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-6 gap-1" role="tablist" aria-label="Product demo stages">
              {DEMO_STAGES.map((stage, idx) => (
                <button
                  key={stage.id}
                  type="button"
                  role="tab"
                  aria-selected={idx === stageIndex}
                  aria-label={stage.label}
                  onClick={() => {
                    setStageIndex(idx);
                    setPlaying(false);
                  }}
                  className={`h-1.5 rounded-full transition-all ${
                    idx === stageIndex ? "bg-[#2563EB]" : idx < stageIndex ? "bg-[#059669]/60" : "bg-[#E2E8F0]"
                  }`}
                />
              ))}
            </div>
          </div>
        </div>

        {/* Bottom Home Bar */}
        <div className="flex justify-center bg-white py-2">
          <span className="h-1 w-24 rounded-full bg-slate-300" aria-hidden="true" />
        </div>
      </div>

      {/* Compact indicator strip for tablet/laptop screens where side badges hide */}
      <div
        aria-hidden="true"
        className="mt-3 hidden grid-cols-2 gap-2 sm:grid xl:hidden"
      >
        <div
          className={`flex items-center gap-1.5 rounded-lg border bg-white/95 px-2.5 py-1 text-[11px] font-semibold shadow-sm ${
            stageIndex >= 1 ? "border-[#2563EB]/30 text-[#0F172A]" : "border-[#E2E8F0] text-[#64748B]"
          }`}
        >
          <ScanEye className="h-3.5 w-3.5 text-[#2563EB]" />
          <span>AI Issue Detected</span>
        </div>
        <div
          className={`flex items-center gap-1.5 rounded-lg border bg-white/95 px-2.5 py-1 text-[11px] font-semibold shadow-sm ${
            stageIndex >= 2 ? "border-[#059669]/35 text-[#0F172A]" : "border-[#E2E8F0] text-[#64748B]"
          }`}
        >
          <MapPin className="h-3.5 w-3.5 text-[#059669]" />
          <span>Location Captured</span>
        </div>
        <div
          className={`flex items-center gap-1.5 rounded-lg border bg-white/95 px-2.5 py-1 text-[11px] font-semibold shadow-sm ${
            stageIndex >= 3 ? "border-[#2563EB]/30 text-[#0F172A]" : "border-[#E2E8F0] text-[#64748B]"
          }`}
        >
          <Building2 className="h-3.5 w-3.5 text-[#2563EB]" />
          <span>Authority Identified</span>
        </div>
        <div
          className={`flex items-center gap-1.5 rounded-lg border bg-white/95 px-2.5 py-1 text-[11px] font-semibold shadow-sm ${
            stageIndex >= 4 ? "border-[#059669]/35 text-[#0F172A]" : "border-[#E2E8F0] text-[#64748B]"
          }`}
        >
          <FileText className="h-3.5 w-3.5 text-[#059669]" />
          <span>Complaint Prepared</span>
        </div>
      </div>

      {/* Explicit Demonstration Disclaimer */}
      <p className="mt-3 text-center text-[11px] font-medium text-[#64748B]">
        Interactive product demonstration &bull; Illustrative workflow preview
      </p>
    </div>
  );
}
