import React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { Button } from "./Button";

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
}

export const ErrorState: React.FC<ErrorStateProps> = ({
  title = "Unable to load data",
  message,
  onRetry,
  retryLabel = "Try Again",
}) => (
  <div
    role="alert"
    className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-rose-200 bg-rose-50/80 p-4 sm:p-5 text-rose-900"
  >
    <div className="flex items-start gap-3">
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#DC2626]" aria-hidden="true" />
      <div>
        <p className="text-sm font-bold text-[#0F172A]">{title}</p>
        <p className="mt-0.5 text-sm text-rose-800">{message}</p>
      </div>
    </div>
    {onRetry ? (
      <Button type="button" variant="outline" size="sm" onClick={onRetry} className="shrink-0 border-rose-200">
        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
        {retryLabel}
      </Button>
    ) : null}
  </div>
);
