import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { ProductDemo } from "./ProductDemo";

/**
 * Immersive full-width hero section presenting CivicX's value proposition alongside
 * the interactive smartphone demonstration.
 */
export function HeroSection() {
  const { user } = useAuth();

  return (
    <section
      id="hero"
      className="relative overflow-hidden bg-gradient-to-b from-[#FFFFFF] via-[#F8FAFC] to-[#FFFFFF] pt-8 pb-14 sm:pt-12 sm:pb-20 lg:pt-16 lg:pb-24"
    >
      {/* Subtle architectural dot pattern + corner atmospheric radial glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage: "radial-gradient(#CBD5E1 1px, transparent 1px)",
          backgroundSize: "24px 24px",
          maskImage: "linear-gradient(to bottom, rgba(0,0,0,0.45), transparent 82%)",
          WebkitMaskImage: "linear-gradient(to bottom, rgba(0,0,0,0.45), transparent 82%)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 left-1/4 h-[420px] w-[640px] -translate-x-1/2 rounded-full blur-[110px]"
        style={{
          background:
            "radial-gradient(ellipse, rgba(37,99,235,0.08) 0%, rgba(5,150,105,0.06) 55%, transparent 100%)",
        }}
      />

      <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 sm:px-6 lg:grid-cols-12 lg:gap-10">
        {/* Left Column */}
        <div className="animate-hero-enter space-y-6 lg:col-span-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E2E8F0] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#0F172A] shadow-sm">
            <span className="h-2 w-2 rounded-full bg-[#059669]" aria-hidden="true" />
            <span>AI-Powered Civic Reporting</span>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight text-[#0F172A] sm:text-[42px] lg:text-[40px] xl:text-[46px] lg:leading-[1.1]">
            <span className="block">Don&apos;t fill a complaint.</span>
            <span className="mt-1 block text-[#2563EB]">Just show the problem.</span>
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-[#64748B] sm:text-lg">
            Report public problems with just a photo. CivicX identifies the issue, captures its location, prepares an
            official complaint and connects you with the appropriate government authority.
          </p>

          <div className="flex flex-wrap items-center gap-3.5 pt-1">
            <Link
              to={user ? "/report" : "/register"}
              className="inline-flex items-center gap-2 rounded-xl bg-[#2563EB] px-6 py-3.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_8px_20px_-4px_rgba(37,99,235,0.45)] hover:bg-[#1D4ED8] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 transition-all"
            >
              <span>Report a Problem</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <a
              href="#how-it-works"
              className="inline-flex items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-5 py-3.5 text-sm font-semibold text-[#0F172A] shadow-sm hover:border-slate-300 hover:bg-slate-50 focus:outline-none focus:ring-4 focus:ring-slate-200/60 transition-all"
            >
              See How It Works
            </a>
          </div>

          <p className="text-xs font-medium tracking-wide text-[#64748B]">
            One photo. The right authority. Transparent tracking.
          </p>
        </div>

        {/* Right Column — Interactive Smartphone Product Demo */}
        <div className="lg:col-span-6">
          <ProductDemo />
        </div>
      </div>
    </section>
  );
}
