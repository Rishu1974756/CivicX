import React, { useEffect, useState } from "react";
import { Building2, Camera, FileText, Home, User } from "lucide-react";
import { Link, useLocation } from "react-router-dom";

interface MobileBottomNavProps {
  hidden?: boolean;
}

const LEFT_ITEMS = [
  { to: "/dashboard", label: "Home", icon: Home },
  { to: "/complaints", label: "Complaints", icon: FileText },
] as const;

const RIGHT_ITEMS = [
  { to: "/services", label: "Services", icon: Building2 },
  { to: "/profile", label: "Profile", icon: User },
] as const;

export const MobileBottomNav: React.FC<MobileBottomNavProps> = ({ hidden = false }) => {
  const { pathname } = useLocation();
  const [keyboardOpen, setKeyboardOpen] = useState(false);

  // Suppress fixed bottom nav cleanly while text inputs are focused on small screens
  useEffect(() => {
    const isTextInput = (el: EventTarget | null) => {
      if (!(el instanceof HTMLElement)) return false;
      const tag = el.tagName;
      if (tag === "TEXTAREA" || tag === "SELECT") return true;
      if (tag === "INPUT") {
        const inputType = (el as HTMLInputElement).type;
        return !["file", "checkbox", "radio", "button", "submit"].includes(inputType);
      }
      return false;
    };

    const onFocusIn = (e: FocusEvent) => {
      if (isTextInput(e.target)) setKeyboardOpen(true);
    };
    const onFocusOut = () => {
      setTimeout(() => {
        if (!isTextInput(document.activeElement)) setKeyboardOpen(false);
      }, 60);
    };
    window.addEventListener("focusin", onFocusIn);
    window.addEventListener("focusout", onFocusOut);
    return () => {
      window.removeEventListener("focusin", onFocusIn);
      window.removeEventListener("focusout", onFocusOut);
    };
  }, []);

  if (hidden || keyboardOpen) return null;

  const isActive = (to: string) => {
    if (to === "/complaints") return pathname === "/complaints" || pathname.startsWith("/complaints/");
    return pathname === to;
  };

  return (
    <nav
      aria-label="Mobile Navigation"
      className="md:hidden fixed inset-x-0 bottom-0 z-40 border-t border-[#E2E8F0] bg-white/95 backdrop-blur-md pb-safe shadow-[0_-4px_20px_rgba(15,23,42,0.06)]"
    >
      <div className="mx-auto grid max-w-md grid-cols-5 items-end px-1.5 pt-1.5">
        {LEFT_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = isActive(item.to);
          return (
            <Link
              key={item.to}
              to={item.to}
              aria-current={active ? "page" : undefined}
              className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-xl px-1 py-1 text-[11px] font-medium transition-colors ${
                active ? "text-[#2563EB] font-semibold" : "text-[#64748B] hover:text-[#0F172A]"
              }`}
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span className="truncate max-w-full">{item.label}</span>
            </Link>
          );
        })}

        {/* Prominent center Report camera action */}
        <div className="flex flex-col items-center justify-center pb-0.5">
          <Link
            to="/report"
            aria-current={pathname === "/report" ? "page" : undefined}
            className="flex -mt-5 h-12 w-12 items-center justify-center rounded-2xl bg-[#2563EB] text-white shadow-lg shadow-blue-600/30 ring-4 ring-white transition-transform active:scale-95 hover:bg-[#1D4ED8]"
            aria-label="Report"
          >
            <Camera className="h-5 w-5" aria-hidden="true" />
          </Link>
          <span
            className={`mt-1 text-[11px] font-semibold ${
              pathname === "/report" ? "text-[#2563EB]" : "text-[#0F172A]"
            }`}
          >
            Report
          </span>
        </div>

        {RIGHT_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = isActive(item.to);
          return (
            <Link
              key={item.to}
              to={item.to}
              aria-current={active ? "page" : undefined}
              className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-xl px-1 py-1 text-[11px] font-medium transition-colors ${
                active ? "text-[#2563EB] font-semibold" : "text-[#64748B] hover:text-[#0F172A]"
              }`}
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span className="truncate max-w-full">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
};
