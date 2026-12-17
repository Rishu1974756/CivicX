import React from "react";
import { ArrowLeft, Bell } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import type { UserProfile } from "../../types/api";
import { BrandLogo } from "../BrandLogo";
import { Avatar } from "../shared/Avatar";

interface MobileHeaderProps {
  title: string;
  showBack?: boolean;
  backTo?: string;
  showLogo?: boolean;
  user: UserProfile | null;
  unreadNotifications?: number;
}

export const MobileHeader: React.FC<MobileHeaderProps> = ({
  title,
  showBack = false,
  backTo,
  showLogo = true,
  user,
  unreadNotifications = 0,
}) => {
  const navigate = useNavigate();

  return (
    <header className="md:hidden sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-[#E2E8F0] bg-white/95 px-4 pt-safe backdrop-blur">
      <div className="flex min-w-0 items-center gap-2.5">
        {showBack ? (
          <button
            type="button"
            onClick={() => (backTo ? navigate(backTo) : navigate(-1))}
            aria-label="Go back"
            className="inline-flex h-10 w-10 -ml-2 items-center justify-center rounded-xl text-[#0F172A] hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
          >
            <ArrowLeft className="h-5 w-5" aria-hidden="true" />
          </button>
        ) : showLogo ? (
          <Link to="/dashboard" aria-label="CivicX Home" className="shrink-0">
            <BrandLogo size="mobile" />
          </Link>
        ) : null}

        {!showLogo || showBack ? (
          <h1 className="truncate text-base font-bold text-[#0F172A]">{title}</h1>
        ) : (
          <span className="sr-only">{title}</span>
        )}
      </div>

      <div className="flex items-center gap-1.5">
        <Link
          to="/notifications"
          aria-label="Notifications"
          className="relative inline-flex h-10 w-10 items-center justify-center rounded-full text-[#475569] hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
        >
          <Bell className="h-5 w-5" aria-hidden="true" />
          {unreadNotifications > 0 ? (
            <span className="absolute right-1.5 top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#2563EB] px-1 text-[9px] font-bold text-white">
              {unreadNotifications > 9 ? "9+" : unreadNotifications}
            </span>
          ) : null}
        </Link>

        <Link
          to="/profile"
          aria-label="Account profile"
          className="inline-flex h-10 w-10 items-center justify-center rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40"
        >
          <Avatar src={user?.profile_picture} fullName={user?.full_name} email={user?.email} size="sm" />
        </Link>
      </div>
    </header>
  );
};
