import { useRef, useState, type FormEvent } from "react";
import { AlertCircle, Info, Loader2, Mail } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import { AuthLayout } from "../components/auth";
import { isValidEmail } from "../components/auth/validation";

/**
 * Forgot password request flow reporting honest backend reset delivery capability.
 */
export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const submitLockRef = useRef(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitLockRef.current) return;
    setError(null);
    setInfoMessage(null);

    const cleanedEmail = email.trim();
    if (!cleanedEmail) {
      setError("Please fill all required fields.");
      return;
    }
    if (!isValidEmail(cleanedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    submitLockRef.current = true;
    setSubmitting(true);
    try {
      const resp = await apiClient.forgotPassword({ email: cleanedEmail });
      setInfoMessage(resp.message);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to process password reset request right now.");
      }
    } finally {
      submitLockRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Forgot Password"
      subtitle="Enter your registered email address to request a password reset."
      footer={
        <p className="text-center text-sm text-slate-600">
          Remembered your password?{" "}
          <Link
            to="/login"
            className="font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
          >
            Back to Sign In
          </Link>
        </p>
      }
    >
      <div className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50/90 px-3.5 py-2.5 text-sm text-rose-700 shadow-sm"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : null}

        {infoMessage ? (
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50/90 px-3.5 py-3 text-sm text-sky-900 shadow-sm"
          >
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" aria-hidden="true" />
            <span>{infoMessage}</span>
          </div>
        ) : null}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
          <div>
            <label htmlFor="forgot-email" className="block text-sm font-medium text-slate-700 mb-1.5">
              Email Address
            </label>
            <div className="relative">
              <Mail
                aria-hidden="true"
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              />
              <input
                id="forgot-email"
                type="email"
                required
                autoComplete="email"
                placeholder="citizen@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-slate-200/90 bg-white/90 pl-10 pr-4 py-2.5 text-sm text-[#0F172A] placeholder:text-slate-400 shadow-sm transition-all hover:border-slate-300 focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/15"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_6px_16px_-4px_rgba(37,99,235,0.45)] hover:bg-[#1D4ED8] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 disabled:opacity-60 disabled:cursor-not-allowed transition-all"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Checking Availability...</span>
              </>
            ) : (
              "Request Password Reset"
            )}
          </button>
        </form>
      </div>
    </AuthLayout>
  );
}
