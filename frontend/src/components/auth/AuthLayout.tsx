import type { ReactNode } from "react";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { BRAND_CONFIG } from "../../config/branding";
import { AuthBackground } from "./AuthBackground";
import { AuthCard } from "./AuthCard";

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}

/**
 * Shared authentication page layout pairing full-screen atmospheric sky with a centered glass card.
 */
export function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <AuthBackground>
      <header className="w-full max-w-6xl mx-auto px-4 pt-3.5 sm:px-6 sm:pt-4 shrink-0 flex items-center justify-between">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 rounded-full border border-slate-200/80 bg-white/80 px-3.5 py-1.5 text-xs font-medium text-[#0F172A] backdrop-blur-md shadow-[0_1px_2px_rgba(15,23,42,0.05)] hover:bg-white hover:border-[#2563EB]/30 hover:text-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 transition-all"
        >
          <ArrowLeft className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Back to Home</span>
        </Link>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-4 py-3 sm:px-6 sm:py-5">
        <AuthCard title={title} subtitle={subtitle} footer={footer}>
          {children}
        </AuthCard>

        <p className="mt-3.5 sm:mt-4 inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
          <ShieldCheck className="h-3.5 w-3.5 text-[#2563EB]" aria-hidden="true" />
          <span>{BRAND_CONFIG.name} &bull; Citizen Privacy Protected &bull; Encrypted Authentication</span>
        </p>
      </main>
    </AuthBackground>
  );
}
