import { useState } from "react";
import { Loader2 } from "lucide-react";
import { ApiError, apiClient } from "../../api/client";

interface GoogleLoginButtonProps {
  disabled?: boolean;
  onError: (message: string) => void;
  onRedirect?: (authorizationUrl: string) => void;
}

/**
 * Single Google OAuth initiation button requesting a backend-generated authorization URL.
 */
export function GoogleLoginButton({
  disabled = false,
  onError,
  onRedirect,
}: GoogleLoginButtonProps) {
  const [loading, setLoading] = useState(false);

  const handleGoogleClick = async () => {
    if (loading || disabled) return;
    setLoading(true);
    try {
      const result = await apiClient.getGoogleAuthUrl();
      if (!result.configured || !result.authorization_url) {
        onError(
          "Google Sign-In is not configured on the server yet. Please configure Google OAuth credentials in .env."
        );
        return;
      }
      if (onRedirect) {
        onRedirect(result.authorization_url);
      } else {
        window.location.assign(result.authorization_url);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        onError(err.message);
      } else {
        onError(
          "Unable to initiate Google Sign-In right now. Please check server configuration or try again."
        );
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <button
      type="button"
      onClick={() => void handleGoogleClick()}
      disabled={disabled || loading}
      className="w-full inline-flex items-center justify-center gap-2.5 rounded-xl border border-slate-200/90 bg-white/95 px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-white hover:border-sky-200 hover:shadow active:scale-[0.99] focus:outline-none focus:ring-4 focus:ring-sky-500/15 disabled:opacity-60 disabled:cursor-not-allowed transition-all"
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin text-sky-600" aria-hidden="true" />
      ) : (
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 shrink-0">
          <path
            fill="#4285F4"
            d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
          />
          <path
            fill="#34A853"
            d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
          />
          <path
            fill="#FBBC05"
            d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
          />
          <path
            fill="#EA4335"
            d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
          />
        </svg>
      )}
      <span>{loading ? "Connecting to Google..." : "Continue with Google"}</span>
    </button>
  );
}
