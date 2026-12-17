from datetime import datetime, timedelta, timezone
import base64
import hashlib
import re
import secrets
from typing import Any, Dict, Optional

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, ConfigurationError, ValidationError


_bearer_scheme = HTTPBearer(auto_error=False)
_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    """Normalize and validate an email address."""
    cleaned = str(email or "").strip().lower()
    if not cleaned or not _EMAIL_REGEX.match(cleaned) or len(cleaned) > 254:
        raise ValidationError("Please provide a valid email address.")
    return cleaned


def normalize_mobile_number(mobile_number: str) -> str:
    """Extract and validate a 10-digit Indian mobile number."""
    digits = re.sub(r"\D", "", str(mobile_number or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in {"6", "7", "8", "9"}:
        raise ValidationError("Please provide a valid 10-digit Indian mobile number.")
    return digits


def validate_password_strength(password: str) -> str:
    """Enforce password length bounds (min 8 chars, max 72 UTF-8 bytes for bcrypt)."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    if len(password.encode("utf-8")) > 72:
        raise ValidationError("Password cannot exceed 72 bytes.")
    return password


def hash_password(password: str) -> str:
    """Hash a validated plaintext password using bcrypt with a random salt."""
    validated = validate_password_strength(password)
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(validated.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash safely."""
    if not password or not password_hash:
        return False
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: str, email: str, settings: Settings) -> str:
    """Create a signed HS256 JWT access token with unique jti for revocation support."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> Dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise AuthenticationError("Invalid authentication token payload.")
    return payload


def extract_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    """Extract Bearer token from Authorization header."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Missing authentication credentials.")
    return credentials.credentials


def get_token_payload(
    token: str = Depends(extract_bearer_token),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """FastAPI dependency returning verified JWT claims."""
    return decode_access_token(token, settings)


def generate_pkce_pair() -> tuple[str, str]:
    """Generate RFC 7636 PKCE (code_verifier, S256 code_challenge) pair."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def create_oauth_state_token(
    settings: Settings,
    provider: str = "google",
    ttl_minutes: int = 10,
    pkce_verifier: Optional[str] = None,
    user_id: Optional[str] = None,
    next_path: Optional[str] = None,
    client_platform: Optional[str] = None,
) -> str:
    """Create a signed short-lived CSRF state JWT for OAuth flows with optional PKCE and user binding."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=ttl_minutes)
    payload: Dict[str, Any] = {
        "provider": provider,
        "nonce": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "oauth_state",
    }
    if pkce_verifier:
        payload["pkce_verifier"] = pkce_verifier
    if user_id:
        payload["uid"] = str(user_id)
    if next_path:
        payload["next"] = str(next_path)[:120]
    if client_platform in {"web", "mobile"}:
        payload["platform"] = client_platform
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def get_oauth_token_fernet(settings: Settings) -> Fernet:
    """Return a Fernet cipher from GMAIL_TOKEN_ENCRYPTION_KEY (or dev/test domain-separated fallback)."""
    raw_key = str(getattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", "") or "").strip()
    if not raw_key:
        if getattr(settings, "APP_ENV", "development").lower() == "production":
            raise ConfigurationError("GMAIL_TOKEN_ENCRYPTION_KEY must be set in production.")
        digest = hashlib.sha256(f"civicx-gmail-token-v1:{settings.JWT_SECRET_KEY}".encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))

    key_bytes = raw_key.encode("utf-8")
    try:
        return Fernet(key_bytes)
    except Exception:
        # Derive a deterministic 32-byte Fernet key if user provided a passphrase or hex secret
        digest = hashlib.sha256(f"civicx-gmail-token-v1:{raw_key}".encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_oauth_token(plaintext: Optional[str], settings: Settings) -> Optional[str]:
    """Encrypt an OAuth access/refresh token before MongoDB storage."""
    value = str(plaintext or "").strip()
    if not value:
        return None
    fernet = get_oauth_token_fernet(settings)
    return fernet.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_oauth_token(ciphertext: Optional[str], settings: Settings) -> Optional[str]:
    """Decrypt a stored OAuth token. Never logs or leaks plaintext on failure."""
    value = str(ciphertext or "").strip()
    if not value:
        return None
    fernet = get_oauth_token_fernet(settings)
    try:
        return fernet.decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise AuthenticationError("Stored Gmail authorization token could not be decrypted. Please reconnect Gmail.") from exc


def verify_oauth_state_token(state: str, settings: Settings, provider: str = "google") -> Dict[str, Any]:
    """Validate and decode a signed OAuth CSRF state token."""
    if not state or not isinstance(state, str):
        raise AuthenticationError("Missing OAuth state parameter.")
    try:
        payload = jwt.decode(
            state,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["nonce", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("OAuth login session expired. Please try again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid OAuth state token.") from exc

    if payload.get("type") != "oauth_state" or payload.get("provider") != provider:
        raise AuthenticationError("Invalid OAuth state payload.")
    return payload


def create_google_link_token(
    *,
    google_id: str,
    email: str,
    full_name: str,
    profile_picture: Optional[str],
    email_verified: bool,
    settings: Settings,
    ttl_minutes: int = 10,
) -> str:
    """Create a signed short-lived verification token binding a verified Google profile for one-time linking."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=ttl_minutes)
    payload: Dict[str, Any] = {
        "type": "google_link",
        "jti": secrets.token_urlsafe(16),
        "google_id": str(google_id).strip(),
        "email": normalize_email(email),
        "full_name": str(full_name or "").strip(),
        "profile_picture": profile_picture,
        "email_verified": bool(email_verified),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def verify_google_link_token(token: str, settings: Settings) -> Dict[str, Any]:
    """Validate and decode a signed one-time Google account-linking token."""
    if not token or not isinstance(token, str):
        raise AuthenticationError("Missing Google account verification token.")
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["google_id", "email", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Google linking session expired. Please click Continue with Google again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid Google verification token.") from exc

    if (
        payload.get("type") != "google_link"
        or not payload.get("google_id")
        or not payload.get("email")
        or payload.get("email_verified") is not True
    ):
        raise AuthenticationError("Invalid or unverified Google account-linking token.")
    return payload
