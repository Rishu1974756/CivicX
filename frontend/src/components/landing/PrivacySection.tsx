import { CheckCircle2, FileCheck, Lock, Shield, UserCheck } from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

const COMMITMENTS = [
  {
    icon: UserCheck,
    title: "Explicit Review Before Submission",
    desc: "Citizens review the detected issue, GPS address, and drafted text—nothing is dispatched until you confirm.",
  },
  {
    icon: FileCheck,
    title: "Authentic Government IDs Only",
    desc: "Official complaint IDs and portal URLs are recorded and displayed solely when returned by an authority.",
  },
  {
    icon: CheckCircle2,
    title: "Verified Official Updates",
    desc: "Resolution progress reflects actual API sync responses where supported—never fabricated progress bars.",
  },
  {
    icon: Lock,
    title: "Protected Account & Evidence Handling",
    desc: "Local passwords are hashed with bcrypt, OAuth ID tokens are verified server-side, and evidence photos upload cleanly for submission.",
  },
  {
    icon: Shield,
    title: "No Portal or Auth Bypassing",
    desc: "CivicX never circumvents government logins, CAPTCHAs, or official portal controls.",
  },
] as const;

/**
 * Transparency and privacy practices grounded strictly in implemented CivicX behavior.
 */
export function PrivacySection() {
  const { ref, visible } = useRevealOnScroll<HTMLElement>();

  return (
    <section
      ref={ref}
      id="privacy"
      className={`border-t border-[#E2E8F0] bg-white py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
          <div className="space-y-3 lg:col-span-5">
            <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#059669]">Privacy &amp; Transparency</p>
            <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
              Your report. Your control.
            </h2>
            <p className="text-base leading-relaxed text-[#64748B]">
              Civic technology earns trust through accuracy and restraint. CivicX puts citizens in control of every
              report and stays honest about what external portals support.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
            {COMMITMENTS.map((item) => (
              <div
                key={item.title}
                className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-5 flex items-start gap-3.5"
              >
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white border border-[#E2E8F0] text-[#059669] shadow-sm">
                  <item.icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h3 className="text-sm font-bold text-[#0F172A]">{item.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#64748B]">{item.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
