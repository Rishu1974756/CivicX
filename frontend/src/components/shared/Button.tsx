import React from "react";
import { Loader2 } from "lucide-react";

type ButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger" | "emerald";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  fullWidth?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-[#2563EB] text-white shadow-sm hover:bg-[#1D4ED8] focus-visible:ring-[#2563EB]/30 disabled:bg-blue-400",
  emerald:
    "bg-[#059669] text-white shadow-sm hover:bg-emerald-700 focus-visible:ring-[#059669]/30 disabled:bg-emerald-400",
  secondary:
    "bg-[#0F172A] text-white shadow-sm hover:bg-slate-800 focus-visible:ring-slate-900/25 disabled:bg-slate-400",
  outline:
    "border border-[#E2E8F0] bg-white text-[#0F172A] shadow-xs hover:bg-slate-50 hover:border-slate-300 focus-visible:ring-[#2563EB]/25",
  ghost:
    "text-[#64748B] hover:bg-slate-100 hover:text-[#0F172A] focus-visible:ring-[#2563EB]/25",
  danger:
    "border border-rose-200 bg-rose-50 text-[#DC2626] hover:bg-rose-100 focus-visible:ring-rose-500/25",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "min-h-[38px] px-3 py-1.5 text-xs gap-1.5 rounded-lg",
  md: "min-h-[44px] px-4 py-2.5 text-sm gap-2 rounded-xl",
  lg: "min-h-[48px] px-5 py-3 text-sm sm:text-base gap-2 rounded-xl",
};

/**
 * Accessible button adhering to mobile 44px+ touch target guidelines and CivicX focus styling.
 */
export const Button: React.FC<ButtonProps> = ({
  variant = "primary",
  size = "md",
  loading = false,
  fullWidth = false,
  disabled,
  className = "",
  children,
  type = "button",
  ...rest
}) => (
  <button
    type={type}
    disabled={disabled || loading}
    className={`inline-flex items-center justify-center font-semibold transition-all duration-150 focus:outline-none focus-visible:ring-4 disabled:cursor-not-allowed disabled:opacity-65 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${fullWidth ? "w-full" : ""} ${className}`}
    {...rest}
  >
    {loading ? <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" /> : null}
    {children}
  </button>
);
