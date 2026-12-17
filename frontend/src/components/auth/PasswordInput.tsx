import { useState, type InputHTMLAttributes, type ReactNode } from "react";
import { Eye, EyeOff, Lock } from "lucide-react";

interface PasswordInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  id: string;
  label: string;
  error?: string;
  rightLabelAction?: ReactNode;
  toggleSubject?: string;
}

/**
 * Reusable accessible password input with show/hide toggle and consistent glass focus rings.
 */
export function PasswordInput({
  id,
  label,
  error,
  rightLabelAction,
  toggleSubject = "entry characters",
  className = "",
  ...inputProps
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div>
      <div className="flex items-center justify-between gap-2 mb-1">
        <label htmlFor={id} className="block text-sm font-medium text-[#0F172A]">
          {label}
        </label>
        {rightLabelAction}
      </div>
      <div className="relative">
        <Lock
          aria-hidden="true"
          className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
        />
        <input
          id={id}
          type={visible ? "text" : "password"}
          aria-invalid={error ? "true" : undefined}
          className={`w-full rounded-xl border bg-white/90 pl-10 pr-11 py-2.5 text-sm text-[#0F172A] placeholder:text-slate-400 shadow-sm transition-all focus:bg-white focus:outline-none focus:ring-4 ${
            error
              ? "border-rose-400 focus:border-rose-500 focus:ring-rose-500/15"
              : "border-slate-200/90 hover:border-slate-300 focus:border-[#2563EB] focus:ring-[#2563EB]/15"
          } ${className}`}
          {...inputProps}
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-label={visible ? `Hide ${toggleSubject}` : `Show ${toggleSubject}`}
          aria-pressed={visible}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 hover:bg-sky-50 hover:text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500/40 transition-colors"
        >
          {visible ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
        </button>
      </div>
      {error ? <p className="mt-1 text-xs font-medium text-rose-600">{error}</p> : null}
    </div>
  );
}
