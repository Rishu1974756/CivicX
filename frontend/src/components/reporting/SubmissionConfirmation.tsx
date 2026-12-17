import React from "react";
import { AlertCircle, CheckCircle2, Mail, ShieldAlert, XCircle } from "lucide-react";
import type { GmailConnectionStatus, PreparedComplaintDraft, UserProfile } from "../../types/api";
import { Button } from "../shared/Button";

interface SubmissionConfirmationProps {
  draft: PreparedComplaintDraft;
  user: UserProfile | null;
  gmailStatus?: GmailConnectionStatus | null;
  connectingGmail?: boolean;
  onConnectGmail?: () => void;
  dirtyEdited: boolean;
  submitting: boolean;
  discarding: boolean;
  sharePersonalInfo?: boolean;
  onChangeSharePersonalInfo?: (val: boolean) => void;
  locationConfirmed?: boolean;
  onChangeLocationConfirmed?: (val: boolean) => void;
  onConfirmSubmit: () => void;
  onDiscard: () => void;
}

/**
 * Mandatory citizen review gate before executing external authority submission.
 * Sticks comfortably to the bottom viewport on mobile while resting cleanly inline on desktop.
 */
export const SubmissionConfirmation: React.FC<SubmissionConfirmationProps> = ({
  draft,
  user,
  gmailStatus,
  connectingGmail = false,
  onConnectGmail,
  dirtyEdited,
  submitting,
  discarding,
  sharePersonalInfo = true,
  onChangeSharePersonalInfo,
  locationConfirmed = true,
  onChangeLocationConfirmed,
  onConfirmSubmit,
  onDiscard,
}) => {
  const needsPhoneNotice = !user?.mobile_number && draft.integration_method === "official_api";
  const demoInfo = draft.demo_mode_info;
  const isDemo = Boolean(demoInfo?.is_demo_mode || draft.app_mode === "demo");
  const gmailConnected = Boolean(gmailStatus ? gmailStatus.connected : demoInfo?.citizen_gmail_connected);
  const connectedEmail = gmailStatus?.gmail_email || demoInfo?.citizen_gmail_email || null;
  const sameAsDemo = Boolean(
    gmailStatus ? gmailStatus.is_same_as_demo_authority : demoInfo?.same_as_demo_authority,
  );
  const requiresGmail = Boolean(
    isDemo && (demoInfo?.actual_demo_recipient || demoInfo?.demo_email_configured),
  );
  const blockedByGmail = Boolean(gmailStatus && requiresGmail && (!gmailConnected || sameAsDemo));

  return (
    <section
      aria-label="Final submission confirmation"
      className="sticky bottom-2 md:static z-20 rounded-3xl border border-blue-200 bg-white/95 backdrop-blur-md p-5 sm:p-6 shadow-lg md:shadow-xs space-y-4"
    >
      {demoInfo?.is_demo_mode ? (
        <div className="rounded-2xl border border-amber-300 bg-amber-50/90 px-4 py-3 text-xs space-y-1.5 text-amber-950">
          <p className="font-bold uppercase tracking-wide text-amber-900">
            Demonstration Only Mode — No Official Government Complaint Registered
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            <p>
              <strong>From (Your Connected Gmail):</strong>{" "}
              <span className="font-mono">
                {connectedEmail || "Not connected yet"}
              </span>
            </p>
            <p>
              <strong>Actual Demo Recipient:</strong>{" "}
              <span className="font-mono">
                {demoInfo.actual_demo_recipient || "Local Demo Record"}
              </span>
            </p>
          </div>
          <p>
            <strong>Intended Authority:</strong> {demoInfo.intended_authority_name}
            {demoInfo.intended_authority_email ? ` (${demoInfo.intended_authority_email})` : " (Official Portal / Directory)"}
          </p>
          {draft.subject ? (
            <p>
              <strong>Email Subject:</strong> <span className="font-mono">{draft.subject}</span>
            </p>
          ) : null}
          {!gmailConnected && requiresGmail ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-300 bg-white px-3 py-2 text-rose-900">
              <span>Connect your Gmail account to send this complaint from your email and receive reply updates automatically.</span>
              {onConnectGmail ? (
                <Button
                  type="button"
                  size="sm"
                  variant="primary"
                  loading={connectingGmail}
                  onClick={onConnectGmail}
                >
                  <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                  Connect Gmail
                </Button>
              ) : null}
            </div>
          ) : null}
          {sameAsDemo ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-300 bg-white px-3 py-2 text-rose-900">
              <span>
                Your connected Gmail (<strong>{connectedEmail}</strong>) matches the Demo Authority inbox. Connect a different citizen Gmail account for a realistic demo.
              </span>
              {onConnectGmail ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  loading={connectingGmail}
                  onClick={onConnectGmail}
                >
                  Switch Gmail Account
                </Button>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-[#D97706]">
          <ShieldAlert className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h3 className="text-base sm:text-lg font-bold text-[#0F172A]">
            Is this really the problem you want to report?
          </h3>
          <p className="mt-1 text-xs sm:text-sm text-[#64748B]">
            Submitting sends your photo, GPS location, complaint summary
            {sharePersonalInfo ? (
              <>
                , and contact details (<strong>{user?.full_name || "Citizen"}</strong> &bull; {user?.email}
                {user?.mobile_number ? ` • ${user.mobile_number}` : ""})
              </>
            ) : (
              " (without personal contact details)"
            )}{" "}
            for <strong>{draft.authority_name}</strong>.
          </p>
        </div>
      </div>

      {onChangeSharePersonalInfo || onChangeLocationConfirmed ? (
        <div className="space-y-2 rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs text-[#0F172A]">
          {onChangeLocationConfirmed ? (
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={locationConfirmed}
                onChange={(e) => onChangeLocationConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#2563EB]"
              />
              <span>I confirm this photograph accurately represents the civic problem at the selected location.</span>
            </label>
          ) : null}
          {onChangeSharePersonalInfo ? (
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={sharePersonalInfo}
                onChange={(e) => onChangeSharePersonalInfo(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#2563EB]"
              />
              <span>Include my name, email, and mobile number in the authority complaint submission for updates.</span>
            </label>
          ) : null}
        </div>
      ) : null}

      {dirtyEdited ? (
        <div className="flex items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-medium text-blue-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
          <span>You edited the prepared complaint — your updated wording and landmark will be submitted upon confirmation.</span>
        </div>
      ) : null}

      {needsPhoneNotice ? (
        <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
          <span>No mobile number is saved on your profile yet; official portal tracking SMS may not reach your phone.</span>
        </div>
      ) : null}

      <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-between gap-2.5 pt-1">
        <Button
          type="button"
          variant="outline"
          size="lg"
          disabled={submitting || discarding}
          loading={discarding}
          onClick={onDiscard}
        >
          <XCircle className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
          No — Retake / Discard
        </Button>

        <Button
          type="button"
          variant="emerald"
          size="lg"
          disabled={submitting || discarding || blockedByGmail}
          loading={submitting}
          onClick={onConfirmSubmit}
        >
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          Yes — Confirm &amp; Submit
        </Button>
      </div>
    </section>
  );
};
