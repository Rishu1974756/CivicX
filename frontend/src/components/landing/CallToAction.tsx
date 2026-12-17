import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

/**
 * Closing call-to-action banner inviting citizens to start reporting with CivicX.
 */
export function CallToAction() {
  const { user } = useAuth();

  return (
    <section className="relative overflow-hidden bg-[#0F172A] py-16 sm:py-20 text-white">
      {/* Subtle atmospheric brand lighting */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/3 h-72 w-96 rounded-full blur-[110px]"
        style={{ background: "radial-gradient(circle, rgba(37,99,235,0.35), transparent 70%)" }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 right-1/4 h-72 w-96 rounded-full blur-[110px]"
        style={{ background: "radial-gradient(circle, rgba(5,150,105,0.28), transparent 70%)" }}
      />

      <div className="relative mx-auto max-w-4xl px-4 text-center sm:px-6 space-y-5">
        <h2 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
          See a problem? Make it count.
        </h2>
        <p className="mx-auto max-w-lg text-base text-slate-300">
          A better community starts with a simple report.
        </p>
        <div className="pt-2">
          <Link
            to={user ? "/report" : "/register"}
            className="inline-flex items-center gap-2 rounded-xl bg-[#2563EB] px-6 py-3.5 text-sm font-semibold text-white shadow-[0_8px_24px_-4px_rgba(37,99,235,0.55)] hover:bg-[#1D4ED8] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/40 transition-all"
          >
            <span>Get Started with CivicX</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  );
}
