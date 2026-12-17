import { useEffect, useRef, useState, type FormEvent } from "react";
import { AlertCircle, Link2, Loader2, ShieldCheck } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { AuthLayout, PasswordInput } from "../components/auth";
import { Avatar } from "../components/shared";
import { BRAND_CONFIG } from "../config/branding";
import { useAuth } from "../context/AuthContext";

interface LinkingChallenge {
  linkToken: string;
  email: string;
  fullName?: string | null;
  profilePicture?: string | null;
  message: string;
}

/**
 * Handles Google OAuth 2.0 redirect callback:
 * - Signs in directly for new or already-linked Google users.
 * - Renders a secure one-time password ownership verification form when an existing
 *   local email/password account matches the verified Google identity.
 */
export function GoogleCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { completeGoogleLogin, completeGoogleLink } = useAuth();

  const [error, setError] = useState<string | null>(null);
  const [linkingChallenge, setLinkingChallenge] = useState<LinkingChallenge | null>(null);
  const [password, setPassword] = useState("");
  const [linkError, setLinkError] = useState<string | null>(null);
  const [submittingLink, setSubmittingLink] = useState(false);

  const processedRef = useRef(false);
  const submitLockRef = useRef(false);

  useEffect(() => {
    if (processedRef.current) return;
    processedRef.current = true;

    const oauthError = searchParams.get("error");
    const code = searchParams.get("code");
    const state = searchParams.get("state");

    if (oauthError) {
      setError(
        oauthError === "access_denied"
          ? "Google Sign-In was cancelled before completion."
          : `Google Sign-In returned an error (${oauthError}).`,
      );
      return;
    }

    if (!code || !state) {
      setError("Incomplete Google authentication callback parameters. Please try signing in again.");
      return;
    }

    void (async () => {
      try {
        const res = await completeGoogleLogin(code, state);
        if (res.requires_linking || res.status === "requires_account_linking") {
          if (!res.link_token || !res.email) {
            setError("Unable to initialize account linking challenge. Please try signing in again.");
            return;
          }
          setLinkingChallenge({
            linkToken: res.link_token,
            email: res.email,
            fullName: res.full_name,
            profilePicture: res.profile_picture,
            message:
              res.message ||
              "Welcome back! You already have a CivicX account. Securely connect your Google account to continue.",
          });
          return;
        }
        navigate("/dashboard", { replace: true });
      } catch (err) {
        if (err instanceof ApiError) {
          setError(err.message);
        } else {
          setError("Unable to complete Google Sign-In. Please try again.");
        }
      }
    })();
  }, [completeGoogleLogin, navigate, searchParams]);

  const handleLinkSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!linkingChallenge || submitLockRef.current) return;
    setLinkError(null);

    if (!password) {
      setLinkError("Please enter your CivicX password to verify account ownership.");
      return;
    }

    submitLockRef.current = true;
    setSubmittingLink(true);
    try {
      await completeGoogleLink(linkingChallenge.linkToken, password);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setLinkError(err.message);
      } else {
        setLinkError("Unable to verify password and connect your Google account right now.");
      }
    } finally {
      submitLockRef.current = false;
      setSubmittingLink(false);
    }
  };

  if (linkingChallenge) {
    return (
      <AuthLayout
        title="Connect Google Account"
        subtitle={linkingChallenge.message}
        footer={
          <p className="text-center text-sm text-slate-600">
            Want a different account?{" "}
            <Link
              to="/login"
              className="font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
            >
              Return to Sign In
            </Link>
          </p>
        }
      >
        <div className="space-y-4">
          {/* Verified Identity Card */}
          <div className="flex items-center gap-3 rounded-2xl border border-blue-100 bg-blue-50/75 px-3.5 py-3">
            <Avatar
              src={linkingChallenge.profilePicture}
              fullName={linkingChallenge.fullName}
              email={linkingChallenge.email}
              size="md"
            />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-[#0F172A]">
                {linkingChallenge.fullName || linkingChallenge.email}
              </p>
              <p className="truncate text-xs text-[#64748B]">{linkingChallenge.email}</p>
            </div>
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold text-[#059669] shadow-xs">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Verified Google
            </span>
          </div>

          <p className="text-xs leading-relaxed text-[#64748B]">
            Verify ownership of your existing CivicX account once by entering your current password. Both Google Sign-In and email/password login will work seamlessly afterward.
          </p>

          {linkError ? (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50/90 px-3.5 py-2.5 text-sm text-rose-700 shadow-sm"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <span>{linkError}</span>
            </div>
          ) : null}

          <form onSubmit={(e) => void handleLinkSubmit(e)} noValidate className="space-y-3.5">
            <PasswordInput
              id="link-account-password"
              label="CivicX Account Password"
              required
              autoComplete="current-password"
              placeholder="Enter your CivicX password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />

            <div className="flex justify-end">
              <Link
                to="/forgot-password"
                className="text-xs font-medium text-[#2563EB] hover:text-[#1D4ED8] hover:underline rounded"
              >
                Forgot Password?
              </Link>
            </div>

            <button
              type="submit"
              disabled={submittingLink}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-blue-600/20 hover:bg-[#1D4ED8] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 disabled:opacity-60 disabled:cursor-not-allowed transition-all"
            >
              {submittingLink ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Link2 className="h-4 w-4" aria-hidden="true" />
              )}
              <span>{submittingLink ? "Connecting Google Account..." : "Verify & Connect Google"}</span>
            </button>
          </form>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title={error ? "Google Sign-In Failed" : "Completing Sign-In"}
      subtitle={
        error
          ? "We could not complete authentication with Google."
          : `Verifying your Google credentials securely with ${BRAND_CONFIG.name}.`
      }
      footer={
        <p className="text-center text-sm text-slate-600">
          <Link
            to="/login"
            className="font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
          >
            Return to Sign In
          </Link>
        </p>
      }
    >
      {error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50/90 px-4 py-3 text-sm text-rose-700 shadow-sm"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : (
        <div className="flex flex-col items-center justify-center py-6 gap-3 text-slate-600">
          <Loader2 className="h-7 w-7 animate-spin text-[#2563EB]" aria-hidden="true" />
          <p className="text-sm font-medium">Verifying Google token...</p>
        </div>
      )}
    </AuthLayout>
  );
}
