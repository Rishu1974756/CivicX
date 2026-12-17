import React from "react";
import { RefreshCw } from "lucide-react";
import { BRAND_CONFIG } from "../config/branding";
import { BrandLogo } from "./BrandLogo";

interface AppErrorBoundaryState {
  hasError: boolean;
}

/**
 * Top-level error boundary rendering an honest CivicX recovery screen if a view crashes unexpectedly.
 */
export class AppErrorBoundary extends React.Component<
  { children: React.ReactNode },
  AppErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): AppErrorBoundaryState {
    return { hasError: true };
  }

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 text-center">
        <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <BrandLogo size="auth" showTagline />
          <h1 className="mt-5 text-xl font-bold text-slate-900">Something went wrong</h1>
          <p className="mt-2 text-sm text-slate-600">
            {BRAND_CONFIG.name} encountered an unexpected display error. Refresh the page or return home to continue.
          </p>
          <div className="mt-6 flex items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-700"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Reload Page
            </button>
            <a
              href="/"
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Go Home
            </a>
          </div>
        </div>
      </div>
    );
  }
}
