import React, { useEffect, useState } from "react";
import { WifiOff } from "lucide-react";

/**
 * Monitors browser connectivity and notifies citizens cleanly when offline
 * without attempting unsafe private-data submission or stale API spoofing.
 */
export const OfflineBanner: React.FC = () => {
  const [online, setOnline] = useState<boolean>(
    typeof navigator !== "undefined" && typeof navigator.onLine === "boolean" ? navigator.onLine : true,
  );

  useEffect(() => {
    const handleOnline = () => setOnline(true);
    const handleOffline = () => setOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  if (online) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs sm:text-sm font-medium text-amber-900"
    >
      <WifiOff className="h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
      <span>You appear to be offline. Live complaint analysis, submission, and status sync require an active connection.</span>
    </div>
  );
};
