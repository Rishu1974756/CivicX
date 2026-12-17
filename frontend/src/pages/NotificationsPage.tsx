import React, { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, ExternalLink, Loader2, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import type { NotificationItem } from "../types/api";

export const NotificationsPage: React.FC = () => {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [checkingUpdates, setCheckingUpdates] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.listNotifications(false, 50);
      setNotifications(resp.notifications);
      setUnreadCount(resp.unread_count);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load notifications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (item: NotificationItem) => {
    const targetId = item.id || item.notification_id;
    if (!targetId || item.read) return;
    try {
      await apiClient.markNotificationRead(targetId);
      setNotifications((prev) =>
        prev.map((n) => ((n.id || n.notification_id) === targetId ? { ...n, read: true } : n)),
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // Ignore transient mark-read error
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await apiClient.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
      setUnreadCount(0);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not mark notifications read.");
    }
  };

  const handleCheckEmailUpdates = async () => {
    setCheckingUpdates(true);
    setStatusMessage(null);
    setError(null);
    try {
      const res = await apiClient.checkTrackingUpdates();
      setStatusMessage(
        `Sync checked (${res.status}): ${res.relevant_count} relevant email(s), ${res.updates_applied} update(s) applied, ${res.queued_for_review} queued for review.`,
      );
      await loadNotifications();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run update check.");
    } finally {
      setCheckingUpdates(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2E8F0] bg-white p-5">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-[#2563EB]">
            <Bell className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-base font-bold text-[#0F172A]">Complaint Notifications</h2>
            <p className="text-xs text-[#64748B]">
              {unreadCount > 0 ? `${unreadCount} unread update(s)` : "All complaint updates caught up"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleCheckEmailUpdates()}
            disabled={checkingUpdates}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-xs font-semibold text-[#0F172A] hover:bg-slate-50 disabled:opacity-60"
          >
            {checkingUpdates ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Check for Updates
          </button>

          {unreadCount > 0 ? (
            <button
              type="button"
              onClick={() => void handleMarkAllRead()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#2563EB] px-3 py-2 text-xs font-semibold text-white hover:bg-[#1D4ED8]"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark All Read
            </button>
          ) : null}
        </div>
      </div>

      {statusMessage ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900">
          {statusMessage}
        </div>
      ) : null}

      {error ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          {error}
        </div>
      ) : null}

      {loading ? (
        <div className="flex items-center justify-center py-12 text-xs text-[#64748B] gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-[#2563EB]" aria-hidden="true" />
          Loading notifications...
        </div>
      ) : notifications.length === 0 ? (
        <div className="rounded-2xl border border-[#E2E8F0] bg-white p-10 text-center">
          <Bell className="mx-auto h-9 w-9 text-slate-300" aria-hidden="true" />
          <p className="mt-3 text-sm font-semibold text-[#0F172A]">No notifications yet</p>
          <p className="mt-1 text-xs text-[#64748B]">
            Submission confirmations, official ticket IDs, inspection alerts, and resolution updates appear here.
          </p>
          <Link
            to="/report"
            className="mt-4 inline-flex items-center rounded-xl bg-[#2563EB] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1D4ED8]"
          >
            Report Civic Issue
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((item, idx) => {
            const key = item.id || item.notification_id || `${item.complaint_id}-${idx}`;
            return (
              <div
                key={key}
                className={`rounded-2xl border p-4 transition-colors ${
                  item.read ? "border-[#E2E8F0] bg-white" : "border-blue-200 bg-blue-50/40"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      {!item.read ? (
                        <span className="h-2 w-2 rounded-full bg-[#2563EB]" aria-label="Unread" />
                      ) : null}
                      <h3 className="text-sm font-bold text-[#0F172A]">{item.title}</h3>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[#475569]">
                        {(item.category || "update").replace(/_/g, " ")}
                      </span>
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-[#334155]">{item.message}</p>
                    <p className="mt-1.5 text-[11px] text-[#64748B]">
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    {!item.read ? (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(item)}
                        className="rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#475569] hover:bg-slate-50"
                      >
                        Mark read
                      </button>
                    ) : null}
                    {item.complaint_id ? (
                      <Link
                        to={`/complaints/${item.complaint_id}`}
                        className="inline-flex items-center gap-1 rounded-lg bg-[#0F172A] px-2.5 py-1.5 text-[11px] font-semibold text-white hover:bg-slate-800"
                      >
                        View Timeline
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    ) : null}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default NotificationsPage;
