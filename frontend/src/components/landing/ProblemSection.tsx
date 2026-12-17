import { ArrowRight, CheckCircle2, Clock, FileWarning, HelpCircle, MapPinOff, PhoneCall } from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

const FRICTION_POINTS = [
  { icon: HelpCircle, text: "Not knowing which department to contact" },
  { icon: FileWarning, text: "Filling lengthy government complaint forms" },
  { icon: MapPinOff, text: "Explaining the exact problem location" },
  { icon: PhoneCall, text: "Calling different authorities" },
  { icon: Clock, text: "Manually following up on complaint resolution" },
] as const;

const TRADITIONAL_STEPS = ["Find Authority", "Fill Form", "Explain Location", "Submit", "Follow Up"] as const;
const CIVICX_STEPS = ["Capture Photo", "Confirm Complaint", "Track"] as const;

/**
 * Problem statement comparing fragmented manual grievance reporting against CivicX.
 */
export function ProblemSection() {
  const { ref, visible } = useRevealOnScroll<HTMLElement>();

  return (
    <section
      ref={ref}
      id="problem"
      className={`border-t border-[#E2E8F0] bg-[#F8FAFC] py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-12">
        <div className="max-w-2xl space-y-3">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2563EB]">Why CivicX</p>
          <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
            Reporting a civic problem shouldn&apos;t be complicated.
          </h2>
          <p className="text-base text-[#64748B]">
            Citizens notice broken infrastructure every day, yet traditional grievance portals turn a two-second photo
            into a multi-step obstacle course.
          </p>
        </div>

        {/* 5 Citizen Friction Points */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {FRICTION_POINTS.map((item) => (
            <div
              key={item.text}
              className="flex items-start gap-3 rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
            >
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-[#64748B]">
                <item.icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="text-xs font-medium leading-relaxed text-[#0F172A]">{item.text}</p>
            </div>
          ))}
        </div>

        {/* Traditional vs CivicX Process Comparison */}
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Traditional Process */}
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-6 lg:col-span-7">
            <div className="flex items-center justify-between gap-2 pb-4 border-b border-[#E2E8F0]">
              <span className="text-xs font-bold uppercase tracking-wider text-[#64748B]">Traditional Process</span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-[#64748B]">
                5 manual steps
              </span>
            </div>
            <div className="mt-5 flex flex-wrap items-center gap-2">
              {TRADITIONAL_STEPS.map((step, index) => (
                <div key={step} className="flex items-center gap-2">
                  <span className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs font-semibold text-[#64748B]">
                    {step}
                  </span>
                  {index < TRADITIONAL_STEPS.length - 1 && (
                    <ArrowRight className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* CivicX Process */}
          <div className="rounded-2xl border border-[#2563EB]/25 bg-gradient-to-br from-white via-blue-50/40 to-emerald-50/40 p-6 shadow-sm lg:col-span-5">
            <div className="flex items-center justify-between gap-2 pb-4 border-b border-[#2563EB]/15">
              <span className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">CivicX Experience</span>
              <span className="rounded-full bg-[#059669]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#059669]">
                3 guided steps
              </span>
            </div>
            <div className="mt-5 flex flex-wrap items-center gap-2">
              {CIVICX_STEPS.map((step, index) => (
                <div key={step} className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-xl border border-[#2563EB]/25 bg-white px-3 py-2 text-xs font-bold text-[#0F172A] shadow-sm">
                    <CheckCircle2 className="h-3.5 w-3.5 text-[#059669]" aria-hidden="true" />
                    {step}
                  </span>
                  {index < CIVICX_STEPS.length - 1 && (
                    <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#2563EB]" aria-hidden="true" />
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
