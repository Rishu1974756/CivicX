import { useEffect, useState } from "react";
import { LogOut, Menu, X } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { BRAND_CONFIG, LANDING_NAV_ITEMS } from "../../config/branding";
import { useAuth } from "../../context/AuthContext";
import { BrandLogo } from "../BrandLogo";

/**
 * Sticky public homepage navigation bar with scroll blur, active section highlight,
 * responsive mobile drawer, and Sign In / Get Started redirects.
 */
export function LandingNavbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);
  const [activeSection, setActiveSection] = useState<string>("hero");
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const elements = LANDING_NAV_ITEMS.map((item) => document.getElementById(item.id)).filter(
      (el): el is HTMLElement => el !== null,
    );
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visibleEntry = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visibleEntry?.target?.id) {
          setActiveSection(visibleEntry.target.id);
        }
      },
      { rootMargin: "-20% 0px -55% 0px", threshold: [0.1, 0.35] },
    );

    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  const handleLogout = () => {
    logout();
    setMenuOpen(false);
    navigate("/");
  };

  return (
    <header
      className={`sticky top-0 z-50 w-full transition-all duration-200 ${
        scrolled
          ? "border-b border-[#E2E8F0] bg-white/90 backdrop-blur-md shadow-[0_1px_3px_rgba(15,23,42,0.05)]"
          : "border-b border-transparent bg-white/75 backdrop-blur-sm"
      }`}
    >
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        {/* Left: Clean CivicX logo without redundant text */}
        <Link
          to="/"
          aria-label={BRAND_CONFIG.name}
          className="inline-flex shrink-0 items-center focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded-lg"
        >
          <span className="md:hidden">
            <BrandLogo size="mobile" />
          </span>
          <span className="hidden md:inline-flex">
            <BrandLogo size="nav" />
          </span>
        </Link>

        {/* Center: Section links */}
        <nav aria-label="Homepage sections" className="hidden items-center gap-1 lg:flex">
          {LANDING_NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <a
                key={item.id}
                href={item.href}
                onClick={() => setActiveSection(item.id)}
                className={`rounded-lg px-2.5 py-1.5 text-[13px] xl:px-3 xl:text-sm font-medium transition-colors whitespace-nowrap ${
                  isActive
                    ? "bg-[#2563EB]/10 text-[#2563EB]"
                    : "text-[#64748B] hover:bg-slate-100/80 hover:text-[#0F172A]"
                }`}
              >
                {item.label}
              </a>
            );
          })}
        </nav>

        {/* Right: Auth / citizen actions */}
        <div className="hidden items-center gap-2.5 lg:flex shrink-0">
          {user ? (
            <>
              <Link
                to="/report"
                className="rounded-lg px-3 py-2 text-sm font-semibold text-[#0F172A] hover:bg-slate-100 transition-colors"
              >
                Report Problem
              </Link>
              <Link
                to="/complaints"
                className="rounded-lg px-3 py-2 text-sm font-medium text-[#64748B] hover:bg-slate-100 hover:text-[#0F172A] transition-colors"
              >
                My Complaints
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2 text-sm font-medium text-[#0F172A] hover:bg-slate-50 transition-colors"
              >
                <LogOut className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="rounded-xl px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-slate-100 transition-colors whitespace-nowrap"
              >
                Sign In
              </Link>
              <Link
                to="/register"
                className="rounded-xl bg-[#2563EB] px-4 py-2 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_4px_12px_rgba(37,99,235,0.25)] hover:bg-[#1D4ED8] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 transition-all whitespace-nowrap"
              >
                Get Started
              </Link>
            </>
          )}
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setMenuOpen((prev) => !prev)}
          className="inline-flex items-center justify-center rounded-lg p-2 text-[#0F172A] hover:bg-slate-100 lg:hidden focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
          aria-label="Toggle navigation"
          aria-expanded={menuOpen}
        >
          {menuOpen ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
        </button>
      </div>

      {/* Mobile responsive navigation drawer */}
      {menuOpen && (
        <div className="border-t border-[#E2E8F0] bg-white px-4 py-4 lg:hidden">
          <nav aria-label="Mobile homepage navigation" className="flex flex-col gap-1">
            {LANDING_NAV_ITEMS.map((item) => (
              <a
                key={item.id}
                href={item.href}
                onClick={() => {
                  setActiveSection(item.id);
                  setMenuOpen(false);
                }}
                className={`rounded-lg px-3 py-2 text-sm font-medium ${
                  activeSection === item.id
                    ? "bg-[#2563EB]/10 text-[#2563EB]"
                    : "text-[#0F172A] hover:bg-slate-50"
                }`}
              >
                {item.label}
              </a>
            ))}

            <div className="mt-3 flex flex-col gap-2 border-t border-[#E2E8F0] pt-3">
              {user ? (
                <>
                  <Link
                    to="/report"
                    onClick={() => setMenuOpen(false)}
                    className="rounded-xl bg-[#2563EB] px-4 py-2.5 text-center text-sm font-semibold text-white"
                  >
                    Report Problem
                  </Link>
                  <Link
                    to="/complaints"
                    onClick={() => setMenuOpen(false)}
                    className="rounded-xl border border-[#E2E8F0] px-4 py-2 text-center text-sm font-medium text-[#0F172A]"
                  >
                    My Complaints
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-center text-sm font-semibold text-rose-700"
                  >
                    Logout
                  </button>
                </>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={() => setMenuOpen(false)}
                    className="rounded-xl border border-[#E2E8F0] px-4 py-2.5 text-center text-sm font-semibold text-[#0F172A] hover:bg-slate-50"
                  >
                    Sign In
                  </Link>
                  <Link
                    to="/register"
                    onClick={() => setMenuOpen(false)}
                    className="rounded-xl bg-[#2563EB] px-4 py-2.5 text-center text-sm font-semibold text-white hover:bg-[#1D4ED8]"
                  >
                    Get Started
                  </Link>
                </>
              )}
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
