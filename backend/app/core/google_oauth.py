from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from typing import Optional, Tuple
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationError,
    ConfigurationError,
    ExternalServiceError,
    ValidationError,
)
from app.core.security import (
    create_oauth_state_token,
    generate_pkce_pair,
    normalize_email,
    verify_oauth_state_token,
)

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


@dataclass(frozen=True)
class VerifiedGoogleProfile:
    """Verified identity claims extracted server-side from Google OAuth ID token."""

    google_id: str
    email: str
    full_name: str
    profile_picture: Optional[str]
    email_verified: bool


def ensure_google_oauth_configured(settings: Settings) -> None:
    """Ensure required Google OAuth environment variables are present."""
    if not settings.has_google_oauth_config:
        raise ConfigurationError(
            "Google Sign-In is not configured on the server yet. "
            "Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in .env."
        )


def build_google_authorization_url(settings: Settings) -> Tuple[str, str]:
    """Build a CSRF & PKCE-protected Google OAuth 2.0 authorization URL and signed state token."""
    ensure_google_oauth_configured(settings)
    verifier, challenge = generate_pkce_pair()
    state = create_oauth_state_token(settings, provider="google", pkce_verifier=verifier)
    state_claims = verify_oauth_state_token(state, settings, provider="google")
    params = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID.strip(),
            "redirect_uri": settings.GOOGLE_REDIRECT_URI.strip(),
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": str(state_claims["nonce"]),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "access_type": "online",
            "prompt": "select_account",
        }
    )
    return f"{GOOGLE_AUTH_URL}?{params}", state


def verify_google_id_token(
    raw_id_token: str,
    settings: Settings,
    expected_nonce: Optional[str] = None,
) -> VerifiedGoogleProfile:
    """Cryptographically verify a Google ID token (signature, iss, aud, exp, optional nonce)."""
    if not raw_id_token or not isinstance(raw_id_token, str):
        raise AuthenticationError("Google authentication response did not include an ID token.")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    try:
        claims = google_id_token.verify_oauth2_token(
            raw_id_token,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID.strip(),
        )
    except ValueError as exc:
        logger.warning("Google ID token verification failed: %s", exc)
        raise AuthenticationError("Invalid or expired Google ID token.") from exc
    except Exception as exc:
        logger.warning("Unexpected error verifying Google ID token: %s", type(exc).__name__)
        raise ExternalServiceError("Unable to verify Google identity right now.") from exc

    issuer = str(claims.get("iss") or "")
    if issuer not in {"accounts.google.com", "https://accounts.google.com"}:
        raise AuthenticationError("Untrusted Google token issuer.")

    expected_aud = settings.GOOGLE_CLIENT_ID.strip()
    token_aud = claims.get("aud")
    if token_aud and str(token_aud) != expected_aud:
        raise AuthenticationError("Google ID token audience mismatch.")

    token_exp = claims.get("exp")
    if token_exp is not None:
        try:
            if float(token_exp) < datetime.now(timezone.utc).timestamp() - 30:
                raise AuthenticationError("Google ID token has expired.")
        except (TypeError, ValueError):
            raise AuthenticationError("Invalid Google ID token expiration claim.")

    token_nonce = claims.get("nonce")
    if expected_nonce and token_nonce and str(token_nonce) != expected_nonce:
        raise AuthenticationError("Google ID token nonce mismatch.")

    google_id = str(claims.get("sub") or "").strip()
    if not google_id:
        raise AuthenticationError("Google profile did not contain a valid subject identifier.")

    email_verified = bool(claims.get("email_verified"))
    if not email_verified:
        raise AuthenticationError("Your Google email address must be verified before signing in.")

    email = normalize_email(str(claims.get("email") or ""))
    full_name = str(claims.get("name") or "").strip() or email.split("@")[0]
    picture_raw = claims.get("picture")
    profile_picture = str(picture_raw).strip() if isinstance(picture_raw, str) and picture_raw.strip() else None

    return VerifiedGoogleProfile(
        google_id=google_id,
        email=email,
        full_name=full_name,
        profile_picture=profile_picture,
        email_verified=email_verified,
    )


def exchange_google_code_for_profile(
    code: str,
    state: str,
    settings: Settings,
) -> VerifiedGoogleProfile:
    """Validate OAuth state + PKCE binding, exchange code, and cryptographically verify ID token."""
    ensure_google_oauth_configured(settings)
    state_claims = verify_oauth_state_token(state, settings, provider="google")

    cleaned_code = str(code or "").strip()
    if not cleaned_code:
        raise ValidationError("Missing Google authorization code.")

    token_form = {
        "code": cleaned_code,
        "client_id": settings.GOOGLE_CLIENT_ID.strip(),
        "client_secret": settings.GOOGLE_CLIENT_SECRET.strip(),
        "redirect_uri": settings.GOOGLE_REDIRECT_URI.strip(),
        "grant_type": "authorization_code",
    }
    if state_claims.get("pkce_verifier"):
        token_form["code_verifier"] = str(state_claims["pkce_verifier"])

    try:
        response = httpx.post(
            GOOGLE_TOKEN_URL,
            data=token_form,
            headers={"Accept": "application/json"},
            timeout=settings.HTTP_TIMEOUT_SECONDS,
        )
    except httpx.TimeoutException as exc:
        raise ExternalServiceError("Timed out contacting Google OAuth token endpoint.", status_code=504) from exc
    except httpx.HTTPError as exc:
        logger.warning("Google OAuth token exchange transport error: %s", type(exc).__name__)
        raise ExternalServiceError("Failed to contact Google OAuth service.") from exc

    if response.status_code != 200:
        logger.warning("Google OAuth token exchange rejected with status %s", response.status_code)
        raise AuthenticationError("Google sign-in authorization could not be verified. Please try again.")

    try:
        payload = response.json()
    except ValueError as exc:
        raise ExternalServiceError("Invalid response returned by Google OAuth service.") from exc

    raw_id_token = payload.get("id_token") if isinstance(payload, dict) else None
    return verify_google_id_token(
        str(raw_id_token or ""),
        settings,
        expected_nonce=str(state_claims.get("nonce") or "") or None,
    )
