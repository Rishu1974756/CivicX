import { useState } from "react";
import { Activity, Camera, FileCheck2, MapPin } from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

interface WorkflowStep {
  number: string;
  title: string;
  description: string;
  icon: typeof Camera;
  previewTitle: string;
  previewDetail: string;
  accent: string;
}

const STEPS: readonly WorkflowStep[] = [
  {
    number: "01",
    title: "Capture",
    description: "Take a photograph or upload an existing image.",
    icon: Camera,
    previewTitle: "Evidence Selected",
    previewDetail: "JPEG / PNG / WEBP validated (up to 10 MB)",
    accent: "text-[#2563EB] bg-[#2563EB]/10 border-[#2563EB]/20",
  },
  {
    number: "02",
    title: "Understand",
    description: "AI identifies the civic problem and GPS captures its location.",
    icon: MapPin,
    previewTitle: "AI + GPS Extracted",
    previewDetail: "Issue class + lat/lon + reverse-geocoded street",
    accent: "text-[#059669] bg-[#059669]/10 border-[#059669]/20",
  },
  {
    number: "03",
    title: "Report",
    description:
      "CivicX identifies the appropriate authority and generates a complaint using official documentation. The citizen reviews and confirms it before submission.",
    icon: FileCheck2,
    previewTitle: "Citizen Confirmation Gate",
    previewDetail: "Review drafted text & confirm Yes before routing",
    accent: "text-[#2563EB] bg-[#2563EB]/10 border-[#2563EB]/20",
  },
  {
    number: "04",
    title: "Track",
    description:
      "View complaint history and check whether the problem is pending, assigned or resolved whenever official updates are available.",
    icon: Activity,
    previewTitle: "Transparent Lifecycle",
    previewDetail: "Prepared → Submitted / Portal Action → Sync Status",
    accent: "text-[#059669] bg-[#059669]/10 border-[#059669]/20",
  },
];

/**
 * Connected four-step workflow timeline (horizontal on desktop, vertical on mobile)
 * with interactive step selection and inline mini interface previews.
 */
export function HowItWorks() {
  const [activeStep, setActiveStep] = useState(0);
  const { ref, visible } = useRevealOnScroll<HTMLElement>();

  return (
    <section
      ref={ref}
      id="how-it-works"
      className={`border-t border-[#E2E8F0] bg-white py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-12">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-xl space-y-2">
            <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#059669]">Workflow</p>
            <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
              One photo. Four simple steps.
            </h2>
          </div>
          <p className="text-sm text-[#64748B] max-w-sm">
            Select any step to inspect how CivicX converts an image into an authority-ready civic report.
          </p>
        </div>

        {/* Connected Timeline */}
        <div className="relative">
          {/* Desktop horizontal connector track */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute left-10 right-10 top-10 hidden h-0.5 bg-[#E2E8F0] lg:block"
          >
            <div
              className="h-full bg-gradient-to-r from-[#2563EB] to-[#059669] transition-all duration-500"
              style={{ width: `${(activeStep / (STEPS.length - 1)) * 100}%` }}
            />
          </div>

          {/* Mobile vertical connector track */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute bottom-10 left-6 top-6 w-0.5 bg-[#E2E8F0] lg:hidden"
          />

          <ol className="grid gap-8 lg:grid-cols-4 lg:gap-6">
            {STEPS.map((step, idx) => {
              const Icon = step.icon;
              const isSelected = activeStep === idx;
              const isPassed = idx <= activeStep;

              return (
                <li key={step.number} className="relative pl-14 lg:pl-0">
                  {/* Step Node */}
                  <button
                    type="button"
                    onClick={() => setActiveStep(idx)}
                    aria-current={isSelected ? "step" : undefined}
                    className="group w-full text-left focus:outline-none"
                  >
                    <div className="flex items-center justify-between lg:mb-5">
                      <span
                        className={`absolute left-1.5 top-0 flex h-10 w-10 items-center justify-center rounded-2xl border text-sm font-bold transition-all lg:static lg:h-20 lg:w-20 lg:flex-col lg:gap-1 ${
                          isSelected
                            ? "border-[#2563EB] bg-[#2563EB] text-white shadow-[0_10px_24px_-6px_rgba(37,99,235,0.45)]"
                            : isPassed
                              ? "border-[#059669]/40 bg-emerald-50 text-[#059669]"
                              : "border-[#E2E8F0] bg-[#F8FAFC] text-[#64748B] group-hover:border-slate-300"
                        }`}
                      >
                        <Icon className="h-4 w-4 lg:h-5 lg:w-5" aria-hidden="true" />
                        <span className="hidden lg:inline text-[11px] font-extrabold tracking-wider">
                          {step.number}
                        </span>
                      </span>

                      <span className="text-3xl font-extrabold tracking-tight text-slate-200 transition-colors group-hover:text-slate-300 hidden lg:inline">
                        {step.number}
                      </span>
                    </div>

                    <div
                      className={`rounded-2xl border p-4 transition-all ${
                        isSelected
                          ? "border-[#2563EB]/30 bg-[#F8FAFC] shadow-sm"
                          : "border-transparent bg-transparent group-hover:bg-[#F8FAFC]/60"
                      }`}
                    >
                      <div className="flex items-baseline gap-2">
                        <span className="text-xs font-extrabold text-[#2563EB] lg:hidden">{step.number}</span>
                        <h3 className="text-lg font-bold text-[#0F172A]">{step.title}</h3>
                      </div>
                      <p className="mt-1.5 text-sm leading-relaxed text-[#64748B]">{step.description}</p>

                      {/* Mini Product Interface Preview */}
                      <div className={`mt-3 rounded-xl border px-3 py-2 text-xs ${step.accent}`}>
                        <div className="font-bold">{step.previewTitle}</div>
                        <div className="mt-0.5 text-[11px] opacity-85">{step.previewDetail}</div>
                      </div>
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
