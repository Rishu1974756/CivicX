import React, { useCallback, useEffect, useState } from "react";
import { Bell, ExternalLink, Mail } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import {
  ComplaintOverview,
  QuickReport,
  RecentComplaints,
  WelcomeSection,
} from "../components/dashboard";
import { Button, ErrorState } from "../components/shared";
import { useAuth } from "../context/AuthContext";
import type { ComplaintRecord, NotificationItem } from "../types/api";

/**
 * Primary authenticated Citizen Overview / Dashboard showing real user stats,
 * quick report CTA, recent complaint tracking, and recent notifications.
 */
export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [complaints, setComplaints] = useState<ComplaintRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [checkingUpdates, setCheckingUpdates] = useState(false);
  const [syncNotice, setSyncNotice] = useState<string | null>(null);

  const loadComplaints = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listMyComplaints();
      setComplaints(data.complaints);
      if (typeof apiClient.listNotifications === "function") {
        apiClient
          .listNotifications(false, 4)
          .then((res) => setNotifications(res.notifications || []))
          .catch(() => setNotifications([]));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load your complaint overview right now.");
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadComplaints();
  }, [loadComplaints]);

  useEffect(() => {
    const hasActiveDemo = complaints.some(
      (c) =>
        (c.app_mode === "demo" || c.is_demo) &&
        !["closed", "citizen_confirmed_resolution", "rejected"].includes(c.internal_status || ""),
    );
    if (!hasActiveDemo || typeof apiClient.checkTrackingUpdates !== "function") return;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      void apiClient
        .checkTrackingUpdates()
        .then((res) => {
          if (res.updates_applied > 0) {
            setSyncNotice(`Automatically synced ${res.updates_applied} new authority reply update(s).`);
            void loadComplaints(true);
          }
        })
        .catch(() => {});
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [complaints, loadComplaints]);

  const handleCheckUpdates = async () => {
    if (typeof apiClient.checkTrackingUpdates !== "function") return;
    setCheckingUpdates(true);
    setSyncNotice(null);
    try {
      const res = await apiClient.checkTrackingUpdates();
      setSyncNotice(
        res.updates_applied > 0
          ? `Applied ${res.updates_applied} complaint status update(s) from Gmail.`
          : res.message || "Checked complaint Gmail threads — no new authority updates yet.",
      );
      if (res.updates_applied > 0) {
        await loadComplaints(true);
      }
    } catch (err) {
      setSyncNotice(err instanceof ApiError ? err.message : "Could not check Gmail updates right now.");
    } finally {
      setCheckingUpdates(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex-1 min-w-0">
          <WelcomeSection user={user} />
        </div>
        {typeof apiClient.checkTrackingUpdates === "function" ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={checkingUpdates}
            onClick={() => void handleCheckUpdates()}
            className="self-start sm:self-center shrink-0"
          >
            <Mail className="h-3.5 w-3.5" aria-hidden="true" />
            Check for Updates
          </Button>
        ) : null}
      </div>

      {syncNotice ? (
        <div className="rounded-2xl border border-blue-200 bg-blue-50/70 px-4 py-2.5 text-xs text-blue-950">
          {syncNotice}
        </div>
      ) : null}

      <QuickReport />

      {error ? (
        <ErrorState
          title="Could not load complaint overview"
          message={error}
          onRetry={() => void loadComplaints()}
        />
      ) : null}

      <ComplaintOverview complaints={complaints} loading={loading} />

      <RecentComplaints complaints={complaints} loading={loading} />

      {notifications.length > 0 ? (
        <section aria-label="Recent notifications" className="rounded-3xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h3 className="text-base font-bold text-[#0F172A]">Recent Notifications</h3>
            </div>
            <Link to="/notifications" className="text-xs font-semibold text-[#2563EB] hover:underline">
              View All
            </Link>
          </div>
          <ul className="space-y-2">
            {notifications.slice(0, 3).map((item, idx) => (
              <li
                key={item.id || item.notification_id || `${item.complaint_id}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-[#0F172A] truncate">{item.title}</p>
                  <p className="text-[#64748B] truncate">{item.message}</p>
                </div>
                {item.complaint_id ? (
                  <Link
                    to={`/complaints/${item.complaint_id}`}
                    className="inline-flex shrink-0 items-center gap-1 font-semibold text-[#2563EB] hover:underline"
                  >
                    Open
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </Link>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
};

export default DashboardPage;
