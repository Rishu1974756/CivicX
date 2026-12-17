import { useRef, useState, type FormEvent } from "react";
import { AlertCircle, Loader2, Mail } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { GoogleLoginButton } from "./GoogleLoginButton";
import { PasswordInput } from "./PasswordInput";
import { isValidEmail } from "./validation";

interface LocationState {
  from?: { pathname?: string };
}

/**
 * Email/password and Google login form with duplicate-submit guard and clear error reporting.
 */
export function LoginForm() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectPath = (location.state as LocationState | null)?.from?.pathname || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const submitLockRef = useRef(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitLockRef.current) return;
    setError(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setError("Please fill all required fields.");
      return;
    }
    if (!isValidEmail(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    submitLockRef.current = true;
    setSubmitting(true);
    try {
      await login(trimmedEmail, password);
      navigate(redirectPath, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Authentication failed. Please check your credentials and try again.");
      }
    } finally {
      submitLockRef.current = false;
      setSubmitting(false);
    }
  };

  return (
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

      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-3.5">
        <div>
          <label htmlFor="login-email" className="block text-sm font-medium text-[#0F172A] mb-1">
            Email Address
          </label>
          <div className="relative">
            <Mail
              aria-hidden="true"
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            />
            <input
              id="login-email"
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

        <PasswordInput
          id="login-password"
          label="Password"
          required
          autoComplete="current-password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          rightLabelAction={
            <Link
              to="/forgot-password"
              className="text-xs font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
            >
              Forgot Password?
            </Link>
          }
        />

        <button
          type="submit"
          disabled={submitting}
          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_6px_16px_-4px_rgba(37,99,235,0.45)] hover:bg-[#1D4ED8] active:scale-[0.99] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 disabled:opacity-60 disabled:cursor-not-allowed transition-all"
        >
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Signing In...</span>
            </>
          ) : (
            "Sign In"
          )}
        </button>
      </form>

      <div className="relative flex items-center py-0.5">
        <div className="flex-grow border-t border-slate-200/80" />
        <span className="mx-3 shrink-0 text-xs font-semibold uppercase tracking-wider text-slate-400">
          OR
        </span>
        <div className="flex-grow border-t border-slate-200/80" />
      </div>

      <GoogleLoginButton disabled={submitting} onError={(msg) => setError(msg)} />
    </div>
  );
}
