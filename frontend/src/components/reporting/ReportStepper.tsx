import React from "react";
import { Check } from "lucide-react";

export type ReportStepKey = "capture" | "analyze" | "review" | "submit";

const STEPS: { key: ReportStepKey; num: number; label: string }[] = [
  { key: "capture", num: 1, label: "Capture" },
  { key: "analyze", num: 2, label: "Analyze" },
  { key: "review", num: 3, label: "Review" },
  { key: "submit", num: 4, label: "Submit" },
];

interface ReportStepperProps {
  currentStep: ReportStepKey;
}

export const ReportStepper: React.FC<ReportStepperProps> = ({ currentStep }) => {
  const activeIdx = STEPS.findIndex((s) => s.key === currentStep);

  return (
    <nav aria-label="Reporting progress" className="rounded-2xl border border-[#E2E8F0] bg-white px-4 py-3 shadow-xs">
      <ol className="grid grid-cols-4 gap-1.5 sm:gap-2">
        {STEPS.map((step, index) => {
          const isComplete = index < activeIdx;
          const isCurrent = index === activeIdx;
          return (
            <li key={step.key} className="flex flex-col sm:flex-row items-center sm:items-center gap-1 sm:gap-2 min-w-0 text-center sm:text-left">
              <span
                className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold transition-colors ${
                  isComplete
                    ? "bg-[#059669] text-white"
                    : isCurrent
                      ? "bg-[#2563EB] text-white ring-4 ring-blue-100"
                      : "bg-slate-100 text-[#64748B]"
                }`}
              >
                {isComplete ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : step.num}
              </span>
              <span
                className={`text-[11px] sm:text-sm font-semibold leading-tight ${
                  isCurrent ? "text-[#0F172A]" : isComplete ? "text-[#059669]" : "text-[#64748B]"
                }`}
              >
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
