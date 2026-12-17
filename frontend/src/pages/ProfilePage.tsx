import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  History,
  LogOut,
  Mail,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Unplug,
} from "lucide-react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import { Avatar, Button } from "../components/shared";
import { formatReadableDateTime } from "../config/designTokens";
import { useAuth } from "../context/AuthContext";
import type { GmailConnectionStatus } from "../types/api";

const GmailConnectionCard: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState<GmailConnectionStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<"connect" | "disconnect" | null>(null);
  const [banner, setBanner] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const loadStatus = useCallback(async () => {
    if (typeof apiClient.getGmailStatus !== "function") {
      setLoading(false);
      return;
    }
    try {
      const res = await apiClient.getGmailStatus();
      setStatus(res);
    } catch {
      // Optional check
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    const gState = searchParams.get("gmail");
    const msg = searchParams.get("message");
    if (gState === "connected") {
      setBanner({
        kind: "success",
        text: "Your Gmail account is now authorized for complaint submission and automatic thread tracking.",
      });
      void loadStatus();
    } else if (gState === "denied" || gState === "error") {
      setBanner({
        kind: "error",
        text: msg || "Gmail permission authorization did not complete.",
      });
    }
  }, [loadStatus, searchParams]);

  const handleConnect = async () => {
    setBusyAction("connect");
    setBanner(null);
    try {
      const res = await apiClient.getGmailAuthUrl("/profile");
      window.location.href = res.authorization_url;
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not initialize Gmail OAuth authorization.",
      });
      setBusyAction(null);
    }
  };

  const handleDisconnect = async () => {
    setBusyAction("disconnect");
    setBanner(null);
    try {
      const res = await apiClient.disconnectGmail();
      setBanner({ kind: "success", text: res.message });
      await loadStatus();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not disconnect Gmail right now.",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const connected = Boolean(status?.connected);

  return (
    <section
      aria-label="Gmail Connection and Tracking Authorization"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Mail className="mt-0.5 h-5 w-5 text-[#2563EB]" aria-hidden="true" />
          <div>
            <h3 className="text-base font-bold text-[#0F172A]">Gmail Submission &amp; Auto-Tracking</h3>
            <p className="text-xs text-[#64748B]">
              Authorize CivicX to dispatch confirmed complaints from your Gmail and read authority replies strictly inside those complaint threads.
            </p>
          </div>
        </div>
        <span
          className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
            status?.is_same_as_demo_authority
              ? "border-amber-300 bg-amber-50 text-amber-800"
              : connected
                ? "border-emerald-200 bg-emerald-50 text-[#059669]"
                : "border-slate-200 bg-slate-100 text-[#64748B]"
          }`}
        >
          {loading
            ? "Checking..."
            : status?.is_same_as_demo_authority
              ? "Switch Account Required"
              : connected
                ? "Gmail Connected"
                : status?.connection_status === "revoked"
                  ? "Permission Revoked"
                  : "Not Connected"}
        </span>
      </div>

      {banner ? (
        <div
          role="status"
          className={`rounded-2xl border px-4 py-2.5 text-xs font-medium ${
            banner.kind === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {banner.text}
        </div>
      ) : null}

      <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs space-y-2 text-[#0F172A]">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <p>
            <span className="text-[#64748B]">Connected Sender Address:</span>{" "}
            <strong className="font-mono">{status?.gmail_email || "None connected"}</strong>
          </p>
          <p>
            <span className="text-[#64748B]">Last Thread Sync:</span>{" "}
            <strong>{status?.last_sync_at ? formatReadableDateTime(status.last_sync_at) : "Not synced yet"}</strong>
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <span
            className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold border ${
              status?.has_send_scope ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-[#64748B]"
            }`}
          >
            gmail.send: {status?.has_send_scope ? "Granted" : "Pending"}
          </span>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold border ${
              status?.has_readonly_scope ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-[#64748B]"
            }`}
          >
            gmail.readonly: {status?.has_readonly_scope ? "Granted" : "Pending"}
          </span>
        </div>
        <p className="text-[11px] text-[#64748B]">
          Privacy guarantee: CivicX never asks for passwords, encrypts OAuth tokens at rest, never scans personal unrelated emails, and follows Google API Limited Use restrictions.
        </p>
      </div>

      {status?.is_same_as_demo_authority ? (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
          Connected Gmail ({status.gmail_email}) matches the Demo Authority inbox. Connect a different citizen Gmail account for realistic demo testing.
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2.5">
        {!connected || status?.is_same_as_demo_authority || status?.connection_status !== "connected" ? (
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busyAction === "connect"}
            disabled={status?.oauth_configured === false}
            onClick={() => void handleConnect()}
          >
            <Mail className="h-3.5 w-3.5" aria-hidden="true" />
            {connected ? "Switch / Reconnect Gmail" : "Connect Gmail"}
          </Button>
        ) : (
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={busyAction === "connect"}
            onClick={() => void handleConnect()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Reconnect Gmail
          </Button>
        )}
        {status?.gmail_email ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={busyAction === "disconnect"}
            onClick={() => void handleDisconnect()}
          >
            <Unplug className="h-3.5 w-3.5 text-[#DC2626]" aria-hidden="true" />
            Disconnect Gmail
          </Button>
        ) : null}
      </div>
    </section>
  );
};

const DeleteAccountCard: React.FC = () => {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const handleDelete = async () => {
    setDeleting(true);
    setErrMsg(null);
    try {
      await apiClient.deleteAccount();
      logout();
      navigate("/");
    } catch (err) {
      setErrMsg(err instanceof ApiError ? err.message : "Could not delete account.");
      setDeleting(false);
    }
  };

  return (
    <section
      aria-label="Account Deletion and Data Removal"
      className="rounded-3xl border border-rose-200 bg-rose-50/40 p-5 sm:p-6 shadow-xs space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-rose-950">Delete Account &amp; Stored OAuth Tokens</h3>
          <p className="text-xs text-rose-800">
            Permanently revoke Gmail access, delete encrypted OAuth tokens, and erase your CivicX account records.
          </p>
        </div>
        {!confirming ? (
          <Button type="button" variant="outline" size="sm" onClick={() => setConfirming(true)}>
            <Trash2 className="h-3.5 w-3.5 text-[#DC2626]" aria-hidden="true" />
            Delete Account
          </Button>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setConfirming(false)}>
              Cancel
            </Button>
            <Button type="button" variant="primary" size="sm" loading={deleting} onClick={() => void handleDelete()}>
              Confirm Permanent Deletion
            </Button>
          </div>
        )}
      </div>
      {errMsg ? <p className="text-xs font-medium text-rose-700">{errMsg}</p> : null}
    </section>
  );
};

export const ProfilePage: React.FC = () => {
  const { user, loginHistory, updateProfile, refreshProfile, logout } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [mobileNumber, setMobileNumber] = useState(user?.mobile_number ?? "");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const hasEditedRef = useRef(false);

  useEffect(() => {
    if (!hasEditedRef.current) {
      setFullName(user?.full_name ?? "");
      setMobileNumber(user?.mobile_number ?? "");
    }
  }, [user]);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const isDirty =
    fullName.trim() !== (user?.full_name ?? "").trim() ||
    mobileNumber.trim() !== (user?.mobile_number ?? "").trim();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);

    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }

    setSaving(true);
    try {
      await updateProfile({
        full_name: fullName.trim(),
        mobile_number: mobileNumber.trim(),
      });
      hasEditedRef.current = false;
      setMessage("Profile updated successfully.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleCancelEdit = () => {
    hasEditedRef.current = false;
    setFullName(user?.full_name ?? "");
    setMobileNumber(user?.mobile_number ?? "");
    setError(null);
    setMessage(null);
  };

  const handleLogout = () => {
    logout();
    navigate("/", { replace: true });
  };

  return (
    <div className="space-y-6 max-w-3xl mx-auto">
      {/* Identity Overview Card */}
      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <Avatar
              src={user?.profile_picture}
              fullName={user?.full_name}
              email={user?.email}
              size="lg"
            />
            <div className="min-w-0">
              <h2 className="text-lg sm:text-xl font-bold leading-snug text-[#0F172A] break-words">
                Profile &amp; Account Settings
              </h2>
              <p className="truncate text-sm text-[#64748B]">{user?.email}</p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {(user?.auth_providers?.includes("local") || user?.auth_provider === "local" || !user?.auth_providers) ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#2563EB]">
                    <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                    Email &amp; Password
                  </span>
                ) : null}
                {(user?.auth_providers?.includes("google") || user?.auth_provider === "google") ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                    <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                    Google Connected
                  </span>
                ) : null}
                {user?.email_verified ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#059669]">
                    Email Verified
                  </span>
                ) : null}
                {user?.mobile_number ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-[#0F172A]">
                    Mobile Added
                  </span>
                ) : null}
              </div>
            </div>
          </div>

          <Button
            type="button"
            variant="danger"
            size="sm"
            onClick={handleLogout}
            className="self-start sm:self-center shrink-0"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            Logout
          </Button>
        </div>

        {!user?.mobile_number ? (
          <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs sm:text-sm text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
            <span>
              Add a 10-digit Indian mobile number below so government portals can associate your citizen ticket with SMS tracking when required.
            </span>
          </div>
        ) : null}
      </section>

      {/* Edit Form */}
      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs">
        <h3 className="text-base font-bold text-[#0F172A]">Personal Information</h3>
        <p className="mt-0.5 text-xs text-[#64748B]">
          Update your citizen name and phone number used during government complaint submission.
        </p>

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-4">
          {error ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs sm:text-sm text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          {message ? (
            <div
              role="status"
              className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs sm:text-sm font-medium text-emerald-900"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#059669]" aria-hidden="true" />
              <span>{message}</span>
            </div>
          ) : null}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="profile-name" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                value={fullName}
                onChange={(e) => {
                  hasEditedRef.current = true;
                  setFullName(e.target.value);
                }}
                className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
              />
            </div>

            <div>
              <label htmlFor="profile-mobile" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
                Mobile Number
              </label>
              <input
                id="profile-mobile"
                type="tel"
                inputMode="numeric"
                placeholder="10-digit mobile number"
                value={mobileNumber}
                onChange={(e) => {
                  hasEditedRef.current = true;
                  setMobileNumber(e.target.value);
                }}
                className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
              />
            </div>
          </div>

          <div>
            <label htmlFor="profile-email" className="block text-xs font-semibold text-[#0F172A] mb-1.5">
              Email Address
            </label>
            <input
              id="profile-email"
              type="email"
              value={user?.email ?? ""}
              disabled
              className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-slate-100 px-3.5 text-sm text-[#64748B]"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button type="submit" variant="primary" size="md" loading={saving}>
              Save Profile Changes
            </Button>
            {isDirty ? (
              <Button type="button" variant="outline" size="md" onClick={handleCancelEdit}>
                Cancel
              </Button>
            ) : null}
          </div>
        </form>
      </section>

      {/* Account Login Activity */}
      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h3 className="text-base font-bold text-[#0F172A]">Recent Sign-In Activity</h3>
        </div>
        {loginHistory.length === 0 ? (
          <p className="text-xs sm:text-sm text-[#64748B]">No recent login events recorded.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {loginHistory.map((item, idx) => (
              <li key={item.id || idx} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[#0F172A]">
                    {formatReadableDateTime(item.login_at || item.login_time)}
                  </span>
                  {item.login_method ? (
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#64748B]">
                      {item.login_method}
                    </span>
                  ) : null}
                </div>
                <span className="font-mono text-[#64748B]">IP: {item.ip_address || "unknown"}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Gmail Submission & Tracking Authorization Section */}
      <GmailConnectionCard />

      {/* Privacy & Permanent Account Deletion */}
      <DeleteAccountCard />
    </div>
  );
};

export default ProfilePage;
