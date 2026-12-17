import { ShieldCheck } from "lucide-react";
import { BRAND_CONFIG } from "../config/branding";
import { BrandLogo } from "./BrandLogo";

/**
 * Compact citizen-facing footer carrying consistent CivicX branding.
 */
export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white/90">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-3 px-4 py-5 sm:flex-row sm:items-center sm:px-6">
        <div className="flex flex-wrap items-center gap-3">
          <BrandLogo size="mobile" />
          <span className="border-l border-slate-200 pl-3 text-xs font-medium text-slate-500">
            {BRAND_CONFIG.subtitle}
          </span>
        </div>

        <div className="inline-flex items-center gap-1.5 text-xs text-slate-500">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          <span>
            {BRAND_CONFIG.name} &bull; Verified Civic Grievance Routing &copy; {new Date().getFullYear()}
          </span>
        </div>
      </div>
    </footer>
  );
}
