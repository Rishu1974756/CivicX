import { useState } from "react";
import { BookOpen, Building2, CheckCircle2, Globe2, Mail, MapPin, ScanEye, Send } from "lucide-react";
import sanitationDemoPhoto from "../../assets/civic-sanitation-demo.jpg";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

interface ResolverCase {
  id: string;
  label: string;
  sector: string;
  location: string;
  authority: string;
  method: string;
  category: string;
}

const RESOLVER_CASES: readonly ResolverCase[] = [
  {
    id: "swachhata",
    label: "Open Manhole • Vijayawada",
    sector: "Drainage & Sewerage",
    location: "Andhra Pradesh • Urban ULB",
    authority: "Swachhata MoHUA — Official API",
    method: "Authorized Government API",
    category: "Category ID 10 — Open Manholes or Drains",
  },
  {
    id: "ap_cdma",
    label: "Road Pothole • Vijayawada",
    sector: "Road Damage & Footpaths",
    location: "Andhra Pradesh • Municipality",
    authority: "AP CDMA / Puraseva",
    method: "Official Portal Handoff",
    category: "AP_ENG_ROAD_01 — Roads & Potholes Repair",
  },
  {
    id: "cpgrams",
    label: "Street Light • Other State",
    sector: "Street Lighting",
    location: "All States • Fallback",
    authority: "CPGRAMS (DARPG)",
    method: "Official Portal Handoff",
    category: "CPGRAMS_URB_LIGHT — Street Lighting Maintenance",
  },
];

const TRACKING_STEPS = [
  { label: "Complaint prepared", status: "done", note: "AI draft & GPS validated" },
  { label: "Submitted", status: "done", note: "Dispatched / portal package created" },
  { label: "Assigned", status: "active", note: "Awaiting municipal engineer review" },
  { label: "Resolved", status: "pending", note: "Synced when authority closes ticket" },
] as const;

/**
 * Bento-grid feature showcase featuring bespoke interactive and visual product previews.
 */
export function FeaturesGrid() {
  const [selectedCaseIndex, setSelectedCaseIndex] = useState(0);
  const { ref, visible } = useRevealOnScroll<HTMLElement>();
  const currentCase = RESOLVER_CASES[selectedCaseIndex];

  return (
    <section
      ref={ref}
      id="features"
      className={`border-t border-[#E2E8F0] bg-white py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-12">
        <div className="max-w-2xl space-y-2">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#059669]">Capabilities</p>
          <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
            Smarter reporting. Less effort.
          </h2>
          <p className="text-base text-[#64748B]">
            Every capability works together behind the scenes so citizens only take a photo and verify the result.
          </p>
        </div>

        {/* Asymmetrical Bento Grid */}
        <div className="grid gap-5 md:grid-cols-6 lg:grid-cols-12">
          {/* 1. AI Vision (Wide Top Left) */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-6 lg:col-span-7">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                  <ScanEye className="h-4 w-4" aria-hidden="true" />
                  AI Vision
                </span>
                <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Automatic Civic Issue Detection</h3>
                <p className="mt-1 text-sm text-[#64748B]">
                  Computer vision classifies the hazard, severity, and visual cues straight from your photo.
                </p>
              </div>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-12 items-center rounded-xl border border-[#E2E8F0] bg-white p-3.5">
              <div className="relative overflow-hidden rounded-lg sm:col-span-6">
                <img
                  src={sanitationDemoPhoto}
                  alt="Overflowing roadside municipal bin analyzed by AI Vision"
                  className="h-36 w-full object-cover"
                />
                <span className="absolute left-2 top-2 rounded bg-[#0F172A]/85 px-2 py-0.5 text-[10px] font-semibold text-white">
                  Example Input Photo
                </span>
              </div>
              <div className="space-y-2 text-xs sm:col-span-6">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-[#0F172A]">Detected Classification</span>
                  <span className="rounded bg-emerald-50 px-2 py-0.5 font-bold text-[#059669]">94%</span>
                </div>
                <div className="rounded-lg bg-[#F8FAFC] p-2.5 space-y-1 text-[11px]">
                  <div>
                    <span className="text-[#64748B]">Issue:</span> <strong>Garbage Dump</strong>
                  </div>
                  <div>
                    <span className="text-[#64748B]">Sector:</span> Solid Waste &amp; Sanitation
                  </div>
                  <div>
                    <span className="text-[#64748B]">Severity:</span>{" "}
                    <span className="font-semibold text-amber-700">HIGH</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 2. Automatic GPS (Top Right) */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-6 lg:col-span-5">
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#059669]">
                <MapPin className="h-4 w-4" aria-hidden="true" />
                Automatic GPS
              </span>
              <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Exact Coordinates Without Typing</h3>
              <p className="mt-1 text-sm text-[#64748B]">
                Captures device GPS with accuracy bounds and reverse-geocodes street, city, and state automatically.
              </p>
            </div>

            <div className="mt-5 rounded-xl border border-[#E2E8F0] bg-white p-4 space-y-3">
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="rounded-lg bg-[#F8FAFC] p-2.5">
                  <div className="text-[10px] font-medium text-[#64748B]">Latitude</div>
                  <div className="mt-0.5 font-bold text-[#0F172A]">16.501066</div>
                </div>
                <div className="rounded-lg bg-[#F8FAFC] p-2.5">
                  <div className="text-[10px] font-medium text-[#64748B]">Longitude</div>
                  <div className="mt-0.5 font-bold text-[#0F172A]">80.672676</div>
                </div>
                <div className="rounded-lg bg-emerald-50 p-2.5">
                  <div className="text-[10px] font-medium text-[#059669]">Accuracy</div>
                  <div className="mt-0.5 font-bold text-[#059669]">&plusmn;18.0 m</div>
                </div>
              </div>
              <div className="flex items-start gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs text-[#0F172A]">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#059669]" aria-hidden="true" />
                <span>MG Road, Patamata, Vijayawada, 520010, Andhra Pradesh</span>
              </div>
            </div>
          </div>

          {/* 3. Intelligent Authority Resolver (Interactive) */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-3 lg:col-span-5">
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                <Building2 className="h-4 w-4" aria-hidden="true" />
                Intelligent Authority Resolver
              </span>
              <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Deterministic Registry Routing</h3>
              <p className="mt-1 text-sm text-[#64748B]">
                Matches verified jurisdiction &amp; sector rules—never inventing endpoints or authority IDs.
              </p>
            </div>

            <div className="mt-5 space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {RESOLVER_CASES.map((rc, idx) => (
                  <button
                    key={rc.id}
                    type="button"
                    onClick={() => setSelectedCaseIndex(idx)}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                      idx === selectedCaseIndex
                        ? "bg-[#2563EB] text-white"
                        : "border border-[#E2E8F0] bg-white text-[#64748B] hover:text-[#0F172A]"
                    }`}
                  >
                    {rc.label}
                  </button>
                ))}
              </div>
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-[#0F172A]">{currentCase.authority}</span>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-[#2563EB]">
                    {currentCase.method}
                  </span>
                </div>
                <div className="text-[11px] text-[#64748B]">{currentCase.location}</div>
                <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5 font-mono text-[10px] text-[#0F172A]">
                  {currentCase.category}
                </div>
              </div>
            </div>
          </div>

          {/* 4. RAG-Powered Complaint Generation */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-3 lg:col-span-7">
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#059669]">
                <BookOpen className="h-4 w-4" aria-hidden="true" />
                RAG-Powered Complaint Generation
              </span>
              <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Grounded in Official Guidelines</h3>
              <p className="mt-1 text-sm text-[#64748B]">
                Authority-isolated documentation is retrieved from ChromaDB to structure accurate, compliant drafts.
              </p>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 text-xs space-y-1.5">
                <div className="text-[10px] font-bold uppercase tracking-wide text-[#059669]">
                  Retrieved Source Chunk
                </div>
                <div className="font-semibold text-[#0F172A]">Integrate_With_Swachhata_App_V2.2.pdf</div>
                <p className="text-[11px] leading-relaxed text-[#64748B]">
                  &ldquo;Category 10: Open Manholes or Drains requires GPS coordinates, landmark, and public URL evidence...&rdquo;
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 text-xs space-y-1.5">
                <div className="text-[10px] font-bold uppercase tracking-wide text-[#2563EB]">
                  Structured Output Draft
                </div>
                <div className="font-semibold text-[#0F172A]">Formal Grievance Package</div>
                <p className="text-[11px] leading-relaxed text-[#64748B]">
                  Includes formal problem summary, public safety risk, required municipal action, and citizen landmark.
                </p>
              </div>
            </div>
          </div>

          {/* 5. Multiple Submission Channels */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-3 lg:col-span-5">
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#2563EB]">
                <Send className="h-4 w-4" aria-hidden="true" />
                Multiple Submission Channels
              </span>
              <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Honest Authority Routing</h3>
              <p className="mt-1 text-sm text-[#64748B]">
                Adapts cleanly to how each authority actually accepts grievances.
              </p>
            </div>

            <div className="mt-5 space-y-2.5">
              <div className="flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold text-[#0F172A]">
                  <CheckCircle2 className="h-4 w-4 text-[#059669]" aria-hidden="true" />
                  Authorized Government API
                </span>
                <span className="text-[10px] font-bold text-[#059669]">Swachhata</span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold text-[#0F172A]">
                  <Mail className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
                  Verified Official Grievance Email
                </span>
                <span className="text-[10px] font-semibold text-[#64748B]">Where accepted</span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold text-[#0F172A]">
                  <Globe2 className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                  Official Grievance Portal
                </span>
                <span className="text-[10px] font-bold text-[#2563EB]">AP CDMA / CPGRAMS</span>
              </div>
            </div>
          </div>

          {/* 6. Complaint Tracking */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 md:col-span-3 lg:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#059669]">
                  Complaint Tracking
                </span>
                <h3 className="mt-1.5 text-xl font-bold text-[#0F172A]">Verified Status Timeline</h3>
                <p className="mt-1 text-sm text-[#64748B]">
                  Distinguishes draft state, portal handoff, and live synced authority resolution.
                </p>
              </div>
              <span className="rounded-full border border-[#E2E8F0] bg-white px-2.5 py-1 text-[10px] font-semibold text-[#64748B]">
                Illustrative Status Example
              </span>
            </div>

            <div className="mt-5 grid gap-2.5 sm:grid-cols-4">
              {TRACKING_STEPS.map((item) => (
                <div key={item.label} className="rounded-xl border border-[#E2E8F0] bg-white p-3 text-xs">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        item.status === "done"
                          ? "bg-[#059669]"
                          : item.status === "active"
                            ? "bg-[#2563EB]"
                            : "bg-slate-300"
                      }`}
                    />
                    <span className="font-bold text-[#0F172A]">{item.label}</span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#64748B]">{item.note}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
