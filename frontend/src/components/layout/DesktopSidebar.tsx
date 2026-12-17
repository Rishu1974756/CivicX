import React from "react";
import {
  Bell,
  Building2,
  Camera,
  ChevronLeft,
  ChevronRight,
  FileText,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  User,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { BrandLogo } from "../BrandLogo";

interface DesktopSidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  onLogout: () => void;
  unreadNotifications?: number;
}

const PRIMARY_LINKS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/report", label: "Report Issue", icon: Camera },
  { to: "/complaints", label: "My Complaints", icon: FileText },
  { to: "/services", label: "Supported Services", icon: Building2 },
  { to: "/notifications", label: "Notifications", icon: Bell },
  { to: "/help", label: "Help & Support", icon: HelpCircle },
] as const;

export const DesktopSidebar: React.FC<DesktopSidebarProps> = ({
  collapsed,
  onToggleCollapse,
  onLogout,
  unreadNotifications = 0,
}) => {
  const { pathname } = useLocation();

  const isRouteActive = (to: string) => {
    if (to === "/complaints") {
      return pathname === "/complaints" || pathname.startsWith("/complaints/");
    }
    return pathname === to;
  };

  return (
    <aside
      aria-label="Citizen workspace navigation"
      className={`hidden md:flex md:flex-col md:shrink-0 border-r border-[#E2E8F0] bg-white transition-[width] duration-200 ease-out sticky top-0 h-screen ${
        collapsed ? "md:w-[76px]" : "md:w-64"
      }`}
    >
      {/* Top logo & collapse toggle */}
      <div
        className={`flex h-16 items-center border-b border-[#E2E8F0] px-4 ${
          collapsed ? "justify-center" : "justify-between"
        }`}
      >
        <Link
          to="/dashboard"
          aria-label="CivicX Overview"
          className="flex items-center rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
        >
          {collapsed ? <BrandLogo variant="icon" size="mobile" /> : <BrandLogo size="nav" />}
        </Link>

        {!collapsed ? (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      {collapsed ? (
        <div className="flex justify-center pt-3">
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Expand sidebar"
            title="Expand sidebar"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {/* Primary navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {PRIMARY_LINKS.map((item) => {
          const Icon = item.icon;
          const active = isRouteActive(item.to);
          return (
            <Link
              key={item.to}
              to={item.to}
              title={collapsed ? item.label : undefined}
              aria-current={active ? "page" : undefined}
              className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40 ${
                collapsed ? "justify-center px-0" : ""
              } ${
                active
                  ? "bg-blue-50 text-[#2563EB] font-semibold"
                  : "text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A]"
              }`}
            >
              <Icon
                className={`h-[18px] w-[18px] shrink-0 ${
                  active ? "text-[#2563EB]" : "text-[#64748B] group-hover:text-[#0F172A]"
                }`}
                aria-hidden="true"
              />
              {!collapsed ? (
                <span className="flex flex-1 items-center justify-between gap-2 truncate">
                  <span className="truncate">{item.label}</span>
                  {item.to === "/notifications" && unreadNotifications > 0 ? (
                    <span className="rounded-full bg-[#2563EB] px-1.5 py-0.5 text-[10px] font-bold text-white">
                      {unreadNotifications > 99 ? "99+" : unreadNotifications}
                    </span>
                  ) : null}
                </span>
              ) : (
                <span className="sr-only">{item.label}</span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Bottom Profile & Logout */}
      <div className="border-t border-[#E2E8F0] p-3 space-y-1">
        <Link
          to="/profile"
          title={collapsed ? "Profile" : undefined}
          aria-current={pathname === "/profile" ? "page" : undefined}
          className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40 ${
            collapsed ? "justify-center px-0" : ""
          } ${
            pathname === "/profile"
              ? "bg-blue-50 text-[#2563EB] font-semibold"
              : "text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A]"
          }`}
        >
          <User
            className={`h-[18px] w-[18px] shrink-0 ${
              pathname === "/profile" ? "text-[#2563EB]" : "text-[#64748B] group-hover:text-[#0F172A]"
            }`}
            aria-hidden="true"
          />
          {!collapsed ? <span>Profile</span> : <span className="sr-only">Profile</span>}
        </Link>

        <button
          type="button"
          onClick={onLogout}
          title={collapsed ? "Logout" : undefined}
          className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-[#64748B] transition-colors hover:bg-rose-50 hover:text-[#DC2626] focus:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/30 ${
            collapsed ? "justify-center px-0" : ""
          }`}
        >
          <LogOut className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
          {!collapsed ? <span>Logout</span> : <span className="sr-only">Logout</span>}
        </button>
      </div>
    </aside>
  );
};
