import { useState } from "react";
import { ArrowRight, Cpu, Database, Layers, MapPinned, ScanEye, Sparkles } from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

interface PipelineNode {
  id: string;
  label: string;
  category: string;
  detail: string;
  status: string;
}

const REPORTING_PIPELINE: readonly PipelineNode[] = [
  {
    id: "photo",
    label: "Photo",
    category: "Client Capture",
    detail: "Camera or uploaded JPEG/PNG/WEBP image validated via magic-byte inspection.",
    status: "Implemented",
  },
  {
    id: "gemini",
    label: "Gemini Vision",
    category: "Computer Vision",
    detail: "Extracts canonical civic sector, issue class, severity, and visual cues from image pixels.",
    status: "Implemented",
  },
  {
    id: "gps",
    label: "GPS",
    category: "Location Intelligence",
    detail: "Captures real device latitude/longitude with accuracy bounds and reverse-geocodes street, city, and state.",
    status: "Implemented",
  },
  {
    id: "resolver",
    label: "Authority Resolver",
    category: "Modular Authority Integrations",
    detail: "Deterministically picks eligible authorities from verified JSON/Python adapters—no LLM guessing.",
    status: "Implemented",
  },
  {
    id: "rag",
    label: "RAG",
    category: "Retrieval-Augmented Generation",
    detail: "LangChain + ChromaDB + HuggingFace embeddings fetch authority-specific rules with source citations.",
    status: "Implemented",
  },
  {
    id: "draft",
    label: "Complaint Generation",
    category: "Automated Complaint Generation",
    detail: "Groq structures a clear formal description, safety impact, and required action from verified data.",
    status: "Implemented",
  },
  {
    id: "confirm",
    label: "Citizen Confirmation",
    category: "Human-in-the-Loop",
    detail: "Citizen edits or approves the prepared draft before any external submission is sent.",
    status: "Implemented",
  },
  {
    id: "authority",
    label: "Government Authority",
    category: "Submission Channel",
    detail: "Routes through authorized official APIs (Swachhata) or guided official portal handoff (AP CDMA, CPGRAMS).",
    status: "Implemented",
  },
];

const TRACKING_PIPELINE = ["Government Response", "Complaint History", "Citizen Updates"] as const;

const PILLARS = [
  {
    icon: ScanEye,
    title: "Computer Vision",
    desc: "Gemini Vision detects sanitation, drainage, road, lighting, and electrical hazards.",
  },
  {
    icon: Database,
    title: "Retrieval-Augmented Generation",
    desc: "ChromaDB isolates official PDF and portal docs per authority so rules never mix.",
  },
  {
    icon: MapPinned,
    title: "Location Intelligence",
    desc: "Browser geolocation + Nominatim structured reverse geocoding pinpoint exact municipal context.",
  },
  {
    icon: Layers,
    title: "Modular Authority Integrations",
    desc: "Adapter plugins allow adding cities and grievance portals without rewriting core workflows.",
  },
  {
    icon: Sparkles,
    title: "Automated Complaint Generation",
    desc: "Groq formats clear authority-compliant drafts while preserving verified location and evidence.",
  },
] as const;

/**
 * Interactive system architecture visualization explaining CivicX's AI, RAG, and tracking flows.
 */
export function TechnologySection() {
  const [selectedNodeId, setSelectedNodeId] = useState<string>("resolver");
  const { ref, visible } = useRevealOnScroll<HTMLElement>();
  const activeNode = REPORTING_PIPELINE.find((n) => n.id === selectedNodeId) ?? REPORTING_PIPELINE[0];

  return (
    <section
      ref={ref}
      id="technology"
      className={`border-t border-[#E2E8F0] bg-[#F8FAFC] py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-12">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl space-y-2">
            <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2563EB]">Architecture</p>
            <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
              Intelligence behind every report.
            </h2>
            <p className="text-base text-[#64748B]">
              Click any node in the pipeline to see how vision, location intelligence, RAG, and authority plugins
              connect cleanly.
            </p>
          </div>
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#E2E8F0] bg-white px-3 py-1 text-xs font-semibold text-[#0F172A]">
            <Cpu className="h-3.5 w-3.5 text-[#059669]" aria-hidden="true" />
            LangGraph Gmail agent: Implemented (Demo &amp; Service Inbox Tracking)
          </span>
        </div>

        {/* Reporting Pipeline Visualization */}
        <div className="rounded-2xl border border-[#E2E8F0] bg-white p-5 sm:p-7 shadow-[0_1px_2px_rgba(15,23,42,0.03)] space-y-6">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-[#0F172A]">Reporting Flow</span>
            <span className="text-[11px] font-medium text-[#64748B]">Interactive Architecture Nodes</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {REPORTING_PIPELINE.map((node, index) => {
              const active = node.id === activeNode.id;
              return (
                <div key={node.id} className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSelectedNodeId(node.id)}
                    aria-pressed={active}
                    className={`rounded-xl border px-3 py-2 text-xs font-semibold transition-all ${
                      active
                        ? "border-[#2563EB] bg-[#2563EB] text-white shadow-sm"
                        : "border-[#E2E8F0] bg-[#F8FAFC] text-[#0F172A] hover:border-[#2563EB]/40"
                    }`}
                  >
                    {node.label}
                  </button>
                  {index < REPORTING_PIPELINE.length - 1 && (
                    <ArrowRight
                      className="animate-pulse-flow h-3.5 w-3.5 shrink-0 text-[#059669]"
                      aria-hidden="true"
                    />
                  )}
                </div>
              );
            })}
          </div>

          {/* Active Node Inspector */}
          <div className="rounded-xl border border-[#2563EB]/20 bg-blue-50/40 p-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-[#0F172A]">{activeNode.label}</span>
                <span className="rounded bg-white px-2 py-0.5 text-[10px] font-semibold text-[#2563EB] border border-[#2563EB]/20">
                  {activeNode.category}
                </span>
              </div>
              <p className="mt-1 text-xs text-[#64748B]">{activeNode.detail}</p>
            </div>
            <span className="w-fit shrink-0 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-[#059669] border border-emerald-200">
              {activeNode.status}
            </span>
          </div>

          {/* Tracking Flow Visualization */}
          <div className="border-t border-[#E2E8F0] pt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-[#059669]">Post-Submission Tracking</span>
            <div className="flex flex-wrap items-center gap-2">
              {TRACKING_PIPELINE.map((stage, idx) => (
                <div key={stage} className="flex items-center gap-2">
                  <span className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-1.5 text-xs font-semibold text-[#0F172A]">
                    {stage}
                  </span>
                  {idx < TRACKING_PIPELINE.length - 1 && (
                    <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#059669]" aria-hidden="true" />
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* 5 Core Technology Highlights */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {PILLARS.map((pillar) => (
            <div key={pillar.title} className="rounded-2xl border border-[#E2E8F0] bg-white p-5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#2563EB]/10 text-[#2563EB]">
                <pillar.icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <h3 className="mt-3 text-sm font-bold text-[#0F172A]">{pillar.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#64748B]">{pillar.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
