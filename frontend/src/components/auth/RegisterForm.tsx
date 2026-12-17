import { useMemo, useRef, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2, Mail, Phone, User } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { GoogleLoginButton } from "./GoogleLoginButton";
import { PasswordInput } from "./PasswordInput";
import {
  evaluatePasswordStrength,
  isValidEmail,
  normalizeIndianMobile,
  utf8ByteLength,
} from "./validation";

interface LocationState {
  from?: { pathname?: string };
}

/**
 * Citizen account registration form with live password strength meter and client/server validation.
 */
export function RegisterForm() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectPath = (location.state as LocationState | null)?.from?.pathname || "/dashboard";

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [mobileNumber, setMobileNumber] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const submitLockRef = useRef(false);

  const strength = useMemo(() => evaluatePasswordStrength(password), [password]);
  const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;
  const passwordsMismatch = confirmPassword.length > 0 && password !== confirmPassword;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitLockRef.current) return;
    setError(null);

    const cleanedName = fullName.trim();
    const cleanedEmail = email.trim();
    const cleanedMobile = mobileNumber.trim();

    if (!cleanedName || !cleanedEmail || !cleanedMobile || !password || !confirmPassword) {
      setError("Please fill all required fields.");
      return;
    }
    if (cleanedName.length < 2) {
      setError("Full name must contain at least 2 characters.");
      return;
    }
    if (!isValidEmail(cleanedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    const normalizedMobile = normalizeIndianMobile(cleanedMobile);
    if (!normalizedMobile) {
      setError("Please enter a valid 10-digit Indian mobile number.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (utf8ByteLength(password) > 72) {
      setError("Password cannot exceed 72 bytes.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    submitLockRef.current = true;
    setSubmitting(true);
    try {
      await register({
        full_name: cleanedName,
        email: cleanedEmail,
        mobile_number: normalizedMobile,
        password,
      });
      navigate(redirectPath, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Registration failed. Please check your details and try again.");
      }
    } finally {
      submitLockRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-3.5">
      {error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50/90 px-3.5 py-2.5 text-sm text-rose-700 shadow-sm"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-2.5">
        <div>
          <label htmlFor="register-full-name" className="block text-sm font-medium text-[#0F172A] mb-1">
            Full Name
          </label>
          <div className="relative">
            <User
              aria-hidden="true"
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            />
            <input
              id="register-full-name"
              type="text"
              required
              autoComplete="name"
              placeholder="Aarav Sharma"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-slate-200/90 bg-white/90 pl-10 pr-4 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 shadow-sm transition-all hover:border-slate-300 focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/15"
            />
          </div>
        </div>

        <div>
          <label htmlFor="register-email" className="block text-sm font-medium text-[#0F172A] mb-1">
            Email Address
          </label>
          <div className="relative">
            <Mail
              aria-hidden="true"
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            />
            <input
              id="register-email"
              type="email"
              required
              autoComplete="email"
              placeholder="citizen@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-slate-200/90 bg-white/90 pl-10 pr-4 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 shadow-sm transition-all hover:border-slate-300 focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/15"
            />
          </div>
        </div>

        <div>
          <label htmlFor="register-mobile" className="block text-sm font-medium text-[#0F172A] mb-1">
            Mobile Number
          </label>
          <div className="relative">
            <Phone
              aria-hidden="true"
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            />
            <input
              id="register-mobile"
              type="tel"
              required
              autoComplete="tel"
              placeholder="9876543210"
              value={mobileNumber}
              onChange={(e) => setMobileNumber(e.target.value)}
              className="w-full rounded-xl border border-slate-200/90 bg-white/90 pl-10 pr-4 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 shadow-sm transition-all hover:border-slate-300 focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/15"
            />
          </div>
        </div>

        <div className="space-y-2">
          <PasswordInput
            id="register-password"
            label="Password"
            required
            autoComplete="new-password"
            placeholder="Minimum 8 characters"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            toggleSubject="entry characters"
          />
          {password.length > 0 ? (
            <div aria-live="polite" className="space-y-1.5 pt-0.5">
              <div className="grid grid-cols-4 gap-1.5" aria-hidden="true">
                {[1, 2, 3, 4].map((segment) => (
                  <div
                    key={segment}
                    className={`h-1.5 rounded-full transition-colors ${
                      strength.score >= segment ? strength.barColor : "bg-slate-200/80"
                    }`}
                  />
                ))}
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className={`font-semibold ${strength.textColor}`}>
                  Strength: {strength.label}
                </span>
                <span className="text-slate-500 truncate max-w-[230px]">{strength.hint}</span>
              </div>
            </div>
          ) : null}
        </div>

        <div className="space-y-1">
          <PasswordInput
            id="register-confirm-password"
            label="Confirm Password"
            required
            autoComplete="new-password"
            placeholder="Re-enter your password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            toggleSubject="confirmation characters"
            error={passwordsMismatch ? "Passwords do not match." : undefined}
          />
          {passwordsMatch ? (
            <p className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              Passwords match
            </p>
          ) : null}
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_6px_16px_-4px_rgba(37,99,235,0.45)] hover:bg-[#1D4ED8] active:scale-[0.99] focus:outline-none focus:ring-4 focus:ring-[#2563EB]/25 disabled:opacity-60 disabled:cursor-not-allowed transition-all"
        >
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Creating Account...</span>
            </>
          ) : (
            "Create Account"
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
