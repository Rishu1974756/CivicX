import { BRAND_CONFIG, LANDING_NAV_ITEMS } from "../../config/branding";
import { BrandLogo } from "../BrandLogo";

/**
 * Public landing footer with CivicX brand mark, quick section links, factual policies/FAQ links,
 * and independent-platform disclaimer.
 */
export function LandingFooter() {
  return (
    <footer className="border-t border-[#E2E8F0] bg-white">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 space-y-8">
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-12">
          {/* Brand Summary */}
          <div className="space-y-3 lg:col-span-5">
            <a href="#hero" aria-label={BRAND_CONFIG.name} className="inline-flex items-center">
              <BrandLogo size="mobile" />
            </a>
            <p className="max-w-sm text-xs leading-relaxed text-[#64748B]">
              {BRAND_CONFIG.description}
            </p>
          </div>

          {/* Quick Navigation */}
          <div className="space-y-2.5 lg:col-span-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0F172A]">Quick Navigation</h3>
            <ul className="grid grid-cols-2 gap-2 text-xs text-[#64748B]">
              {LANDING_NAV_ITEMS.map((item) => (
                <li key={item.id}>
                  <a href={item.href} className="hover:text-[#2563EB] transition-colors">
                    {item.label}
                  </a>
                </li>
              ))}
              <li>
                <a href="#technology" className="hover:text-[#2563EB] transition-colors">
                  Technology
                </a>
              </li>
            </ul>
          </div>

          {/* Governance & Transparency Anchors (only verified working sections, zero fake contact details) */}
          <div className="space-y-2.5 lg:col-span-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0F172A]">Transparency</h3>
            <ul className="space-y-2 text-xs text-[#64748B]">
              <li>
                <a href="#privacy" className="hover:text-[#2563EB] transition-colors">
                  Privacy Practices
                </a>
              </li>
              <li>
                <a href="#privacy" className="hover:text-[#2563EB] transition-colors">
                  Platform Scope &amp; Control
                </a>
              </li>
              <li>
                <a href="#faq" className="hover:text-[#2563EB] transition-colors">
                  Help &amp; FAQ
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="flex flex-col gap-3 border-t border-[#E2E8F0] pt-6 text-xs text-[#64748B] sm:flex-row sm:items-center sm:justify-between">
          <p>{BRAND_CONFIG.disclaimer}</p>
          <p className="shrink-0 font-medium text-[#0F172A]">
            &copy; {new Date().getFullYear()} {BRAND_CONFIG.name}. All rights reserved.
          </p>
        </div>
      </div>
    </footer>
  );
}
