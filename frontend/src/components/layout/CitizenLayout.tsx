import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { apiClient } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useCitizenShell } from "../../context/CitizenShellContext";
import { useIsDesktop } from "../../hooks/useMediaQuery";
import { OfflineBanner } from "../shared/OfflineBanner";
import { DesktopHeader } from "./DesktopHeader";
import { DesktopSidebar } from "./DesktopSidebar";
import { MobileBottomNav } from "./MobileBottomNav";
import { MobileHeader } from "./MobileHeader";

const SIDEBAR_STORAGE_KEY = "civicx_sidebar_collapsed";

interface RouteMeta {
  title: string;
  breadcrumb: { label: string; to?: string }[];
  showBack?: boolean;
  backTo?: string;
  showMobileLogo?: boolean;
}

function getRouteMeta(pathname: string): RouteMeta {
  if (pathname === "/dashboard") {
    return {
      title: "Citizen Overview",
      breadcrumb: [{ label: "CivicX", to: "/dashboard" }, { label: "Overview" }],
      showMobileLogo: true,
    };
  }
  if (pathname === "/report") {
    return {
      title: "Report Civic Issue",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "Report Issue" }],
      showMobileLogo: true,
    };
  }
  if (pathname === "/complaints") {
    return {
      title: "My Complaints",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "My Complaints" }],
      showMobileLogo: true,
    };
  }
  if (pathname.startsWith("/complaints/")) {
    return {
      title: "Complaint Details",
      breadcrumb: [
        { label: "Overview", to: "/dashboard" },
        { label: "My Complaints", to: "/complaints" },
        { label: "Details" },
      ],
      showBack: true,
      backTo: "/complaints",
      showMobileLogo: false,
    };
  }
  if (pathname === "/services") {
    return {
      title: "Supported Services",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "Supported Services" }],
      showMobileLogo: true,
    };
  }
  if (pathname === "/notifications") {
    return {
      title: "Notifications",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "Notifications" }],
      showMobileLogo: true,
    };
  }
  if (pathname === "/help") {
    return {
      title: "Help & Support",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "Help & Support" }],
      showBack: true,
      backTo: "/dashboard",
      showMobileLogo: false,
    };
  }
  if (pathname === "/profile") {
    return {
      title: "Profile & Settings",
      breadcrumb: [{ label: "Overview", to: "/dashboard" }, { label: "Profile" }],
      showMobileLogo: true,
    };
  }
  return {
    title: "CivicX Citizen Portal",
    breadcrumb: [{ label: "CivicX" }],
    showMobileLogo: true,
  };
}

/**
 * Unified authenticated citizen shell adapting seamlessly between
 * desktop collapsible sidebar workspace and native-like mobile navigation.
 */
export const CitizenLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { hideMobileBottomNav } = useCitizenShell();
  const isDesktop = useIsDesktop();

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      // Ignore storage unavailability
    }
  }, [collapsed]);

  const handleLogout = () => {
    logout();
    navigate("/", { replace: true });
  };

  const [unreadNotifications, setUnreadNotifications] = useState(0);

  useEffect(() => {
    let active = true;
    if (typeof apiClient.listNotifications !== "function") return;
    apiClient
      .listNotifications(true, 20)
      .then((res) => {
        if (active && typeof res?.unread_count === "number") {
          setUnreadNotifications(res.unread_count);
        }
      })
      .catch(() => {
        // Ignore transient notification count fetch failure
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  const meta = getRouteMeta(pathname);

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-[#0F172A]">
      {isDesktop ? (
        <DesktopSidebar
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((prev) => !prev)}
          onLogout={handleLogout}
          unreadNotifications={unreadNotifications}
        />
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <OfflineBanner />
        {isDesktop ? (
          <DesktopHeader
            title={meta.title}
            breadcrumb={meta.breadcrumb}
            user={user}
            onLogout={handleLogout}
            unreadNotifications={unreadNotifications}
          />
        ) : (
          <MobileHeader
            title={meta.title}
            showBack={meta.showBack}
            backTo={meta.backTo}
            showLogo={meta.showMobileLogo}
            user={user}
            unreadNotifications={unreadNotifications}
          />
        )}

        <main
          className={`flex-1 w-full mx-auto max-w-6xl px-4 py-5 sm:px-6 lg:px-8 ${
            !isDesktop && !hideMobileBottomNav ? "pb-24" : "pb-8"
          }`}
        >
          {children}
        </main>
      </div>

      {!isDesktop ? <MobileBottomNav hidden={hideMobileBottomNav} /> : null}
    </div>
  );
};
