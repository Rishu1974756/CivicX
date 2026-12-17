import React, { useEffect, useRef, useState } from "react";
import { Bell, Camera, ChevronDown, ChevronRight, HelpCircle, LogOut, User } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import type { UserProfile } from "../../types/api";
import { Avatar } from "../shared/Avatar";

interface DesktopHeaderProps {
  title: string;
  breadcrumb?: { label: string; to?: string }[];
  user: UserProfile | null;
  onLogout: () => void;
  unreadNotifications?: number;
}

export const DesktopHeader: React.FC<DesktopHeaderProps> = ({
  title,
  breadcrumb,
  user,
  onLogout,
  unreadNotifications = 0,
}) => {
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEsc);
    };
  }, [menuOpen]);

  return (
    <header className="hidden md:flex h-16 shrink-0 items-center justify-between border-b border-[#E2E8F0] bg-white/95 px-6 lg:px-8 backdrop-blur sticky top-0 z-30">
      <div className="min-w-0">
        {breadcrumb && breadcrumb.length > 0 ? (
          <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-xs text-[#64748B]">
            {breadcrumb.map((item, index) => (
              <React.Fragment key={`${item.label}-${index}`}>
                {index > 0 ? <ChevronRight className="h-3 w-3 text-slate-400" aria-hidden="true" /> : null}
                {item.to ? (
                  <Link to={item.to} className="hover:text-[#0F172A] transition-colors">
                    {item.label}
                  </Link>
                ) : (
                  <span className="truncate font-medium text-[#0F172A]">{item.label}</span>
                )}
              </React.Fragment>
            ))}
          </nav>
        ) : null}
        <h1 className="truncate text-lg font-bold tracking-tight text-[#0F172A]">{title}</h1>
      </div>

      <div className="flex items-center gap-3">
        <Link
          to="/notifications"
          aria-label="Notifications"
          className="relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
          {unreadNotifications > 0 ? (
            <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#2563EB] px-1 text-[10px] font-bold text-white">
              {unreadNotifications > 99 ? "99+" : unreadNotifications}
            </span>
          ) : null}
        </Link>

        {pathname !== "/report" ? (
          <Link
            to="/report"
            className="inline-flex items-center gap-2 rounded-xl bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-[#1D4ED8] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
          >
            <Camera className="h-3.5 w-3.5" aria-hidden="true" />
            Report Issue
          </Link>
        ) : null}

        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-expanded={menuOpen}
            aria-haspopup="menu"
            className="flex items-center gap-2.5 rounded-xl border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-left hover:bg-slate-50 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/30"
          >
            <Avatar src={user?.profile_picture} fullName={user?.full_name} email={user?.email} size="sm" />
            <div className="hidden lg:block max-w-[150px]">
              <p className="truncate text-xs font-semibold text-[#0F172A]">{user?.full_name || "Citizen"}</p>
              <p className="truncate text-[11px] text-[#64748B]">{user?.email || ""}</p>
            </div>
            <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
          </button>

          {menuOpen ? (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-56 rounded-2xl border border-[#E2E8F0] bg-white p-1.5 shadow-lg z-40"
            >
              <div className="px-3 py-2 border-b border-slate-100">
                <p className="truncate text-xs font-semibold text-[#0F172A]">{user?.full_name}</p>
                <p className="truncate text-[11px] text-[#64748B]">{user?.email}</p>
              </div>
              <Link
                to="/profile"
                role="menuitem"
                className="mt-1 flex items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-[#0F172A] hover:bg-slate-50"
              >
                <User className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
                Profile &amp; Settings
              </Link>
              <Link
                to="/help"
                role="menuitem"
                className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-[#0F172A] hover:bg-slate-50"
              >
                <HelpCircle className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
                Help &amp; Support
              </Link>
              <button
                type="button"
                role="menuitem"
                onClick={onLogout}
                className="mt-1 flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-[#DC2626] hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Logout
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
};
