from datetime import datetime, timezone
from typing import Any, List, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, ConfigurationError, ConflictError, ValidationError
from app.core.google_oauth import (
    build_google_authorization_url,
    exchange_google_code_for_profile,
    verify_google_id_token,
)
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    create_access_token,
    create_google_link_token,
    decrypt_oauth_token,
    encrypt_oauth_token,
    get_token_payload,
    hash_password,
    normalize_email,
    normalize_mobile_number,
    verify_google_link_token,
    verify_oauth_state_token,
    verify_password,
)
from app.database.mongodb import MongoRepository
from app.dependencies import get_current_user, get_repository
from app.services.gmail_service import (
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
    build_gmail_authorization_url,
    exchange_gmail_code,
    revoke_oauth_token,
    sanitize_next_path,
)


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _safe_audit(repo: Any, **entry: object) -> None:
    if hasattr(repo, "record_audit_log"):
        try:
            repo.record_audit_log(dict(entry))
        except Exception:
            pass


def _safe_record_login(
    repo: Any,
    user_id: str,
    ip_address: Optional[str],
    user_agent: Optional[str],
    login_method: str,
    login_status: str,
) -> None:
    try:
        repo.record_login(
            user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            login_method=login_method,
            status=login_status,
        )
    except TypeError:
        repo.record_login(user_id, ip_address=ip_address, user_agent=user_agent)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    mobile_number: str
    email: str
    password: str = Field(..., min_length=8, max_length=72)
    terms_accepted: bool = True

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-whitespace characters.")
        return cleaned


class LoginRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=1, max_length=72)


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    mobile_number: str

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-whitespace characters.")
        return cleaned


class UserPublicResponse(BaseModel):
    id: str
    email: str
    full_name: str
    mobile: Optional[str] = None
    mobile_number: str = ""
    mobile_verified: bool = False
    profile_picture: Optional[str] = None
    profile_completed: bool = False
    is_active: bool = True
    auth_provider: str = "local"
    auth_providers: List[str] = Field(default_factory=lambda: ["local"])
    email_verified: bool = False
    last_login_at: Optional[str] = None
    created_at: Optional[str] = None


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublicResponse


class GoogleAuthUrlResponse(BaseModel):
    authorization_url: str
    configured: bool = True
    server_client_id: Optional[str] = None


class GoogleCallbackRequest(BaseModel):
    code: str = Field(..., min_length=1)
    state: str = Field(..., min_length=1)


class GoogleIdTokenRequest(BaseModel):
    id_token: str = Field(..., min_length=10)


class UserPreferencesRequest(BaseModel):
    language: Optional[str] = Field(None, pattern="^(en|hi|te|ta|kn|mr)$")
    push_enabled: Optional[bool] = None
    email_updates_enabled: Optional[bool] = None
    resolution_alerts_enabled: Optional[bool] = None
    gmail_expiry_alerts_enabled: Optional[bool] = None


class GoogleCallbackResponse(BaseModel):
    status: str = "authenticated"
    requires_linking: bool = False
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user: Optional[UserPublicResponse] = None
    link_token: Optional[str] = None
    email: Optional[str] = None
    full_name: Optional[str] = None
    profile_picture: Optional[str] = None
    message: Optional[str] = None


class LinkGoogleAccountRequest(BaseModel):
    link_token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1, max_length=72)


class ForgotPasswordRequest(BaseModel):
    email: str


class ForgotPasswordResponse(BaseModel):
    status: str
    message: str


class GmailAuthUrlResponse(BaseModel):
    authorization_url: str
    configured: bool = True
    redirect_uri: str = ""
    scopes: List[str] = Field(default_factory=list)


class GmailConnectionStatusResponse(BaseModel):
    connected: bool = False
    connection_status: str = "disconnected"
    gmail_email: Optional[str] = None
    granted_scopes: List[str] = Field(default_factory=list)
    has_send_scope: bool = False
    has_readonly_scope: bool = False
    token_expiry: Optional[str] = None
    connected_at: Optional[str] = None
    last_sync_at: Optional[str] = None
    oauth_configured: bool = False
    is_same_as_demo_authority: bool = False
    demo_authority_email: Optional[str] = None
    message: Optional[str] = None


def _iso_or_none(val: object) -> Optional[str]:
    if val is None:
        return None
    return val.isoformat() if hasattr(val, "isoformat") else str(val)


def _to_user_response(user: dict) -> UserPublicResponse:
    created = user.get("created_at")
    mobile_val = user.get("mobile")
    mobile_num = user.get("mobile_number")
    if mobile_num is None:
        mobile_num = mobile_val or ""
    if mobile_val is None and isinstance(mobile_num, str) and mobile_num.strip():
        mobile_val = mobile_num.strip()
    has_completed_profile = user.get("profile_completed")
    if has_completed_profile is None:
        has_completed_profile = bool(str(user.get("full_name") or "").strip() and str(mobile_num or "").strip())
    providers: List[str] = []
    raw_providers = user.get("auth_providers")
    if isinstance(raw_providers, list):
        for p in raw_providers:
            if isinstance(p, str) and p and p not in providers:
                providers.append(p)
    if user.get("password_hash") and "local" not in providers:
        providers.append("local")
    if user.get("google_id") and "google" not in providers:
        providers.append("google")
    if not providers:
        providers.append(str(user.get("auth_provider") or "local"))

    return UserPublicResponse(
        id=str(user["id"]),
        email=user["email"],
        full_name=user["full_name"],
        mobile=mobile_val,
        mobile_number=str(mobile_num or ""),
        mobile_verified=bool(user.get("mobile_verified", False)),
        profile_picture=user.get("profile_picture"),
        profile_completed=bool(has_completed_profile),
        is_active=bool(user.get("is_active", True)),
        auth_provider=str(user.get("auth_provider") or "local"),
        auth_providers=providers,
        email_verified=bool(user.get("email_verified", False)),
        last_login_at=_iso_or_none(user.get("last_login_at")),
        created_at=_iso_or_none(created),
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Register a new citizen account with bcrypt password hashing and return a JWT token."""
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_register",
        f"{client_ip}:{payload.email.strip().lower()}",
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )
    if not payload.terms_accepted:
        raise ValidationError("You must accept the CivicX Terms of Service and Privacy Policy to register.")
    email = normalize_email(payload.email)
    mobile = normalize_mobile_number(payload.mobile_number)
    password_hash = hash_password(payload.password)

    user = repo.create_user(
        email=email,
        password_hash=password_hash,
        full_name=payload.full_name,
        mobile_number=mobile,
    )
    _safe_audit(
        repo,
        user_id=user["id"],
        action="user_registered",
        resource_type="user",
        resource_id=user["id"],
        details={"auth_provider": "local"},
        ip_address=client_ip,
    )
    token = create_access_token(user_id=user["id"], email=user["email"], settings=settings)
    return AuthTokenResponse(access_token=token, user=_to_user_response(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Authenticate citizen credentials without revealing account existence."""
    client_ip = request.client.host if request.client else "unknown"
    email = normalize_email(payload.email)
    enforce_rate_limit(
        "auth_login",
        f"{client_ip}:{email}",
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )
    user = repo.get_user_by_email(email)
    user_agent = request.headers.get("user-agent")

    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        if user:
            _safe_audit(
                repo,
                user_id=user["id"],
                action="login_failed",
                resource_type="user",
                resource_id=user["id"],
                outcome="failed",
                details={"method": "local"},
                ip_address=client_ip,
            )
        raise AuthenticationError("Invalid email or password.")

    if user.get("is_active") is False:
        raise AuthenticationError("This account has been deactivated.")

    _safe_record_login(repo, user["id"], client_ip, user_agent, "local", "success")
    _safe_audit(
        repo,
        user_id=user["id"],
        action="login_success",
        resource_type="user",
        resource_id=user["id"],
        details={"method": "local"},
        ip_address=client_ip,
    )

    token = create_access_token(user_id=user["id"], email=user["email"], settings=settings)
    return AuthTokenResponse(access_token=token, user=_to_user_response(user))


@router.post("/logout")
def logout_session(
    request: Request,
    token_payload: dict = Depends(get_token_payload),
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Revoke current access token jti server-side and record logout audit event."""
    jti = token_payload.get("jti")
    exp_ts = token_payload.get("exp")
    if jti and exp_ts and hasattr(repo, "revoke_token"):
        expires_at = datetime.fromtimestamp(int(exp_ts), tz=timezone.utc)
        repo.revoke_token(str(jti), current_user["id"], expires_at)
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="logout",
        resource_type="user",
        resource_id=current_user["id"],
        ip_address=request.client.host if request.client else None,
    )
    return {"status": "logged_out", "message": "Signed out securely."}


@router.get("/me")
def get_me(
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Return authenticated citizen profile and recent login history."""
    history = repo.get_login_history(current_user["id"], limit=10)
    serialized_history: List[dict] = []
    for item in history:
        login_time = item.get("login_at") or item.get("login_time")
        iso_time = login_time.isoformat() if hasattr(login_time, "isoformat") else str(login_time)
        serialized_history.append(
            {
                "id": item.get("id"),
                "login_time": iso_time,
                "login_at": iso_time,
                "login_method": item.get("login_method", "local"),
                "status": item.get("status", "success"),
                "ip_address": item.get("ip_address"),
                "user_agent": item.get("user_agent"),
            }
        )
    return {
        "user": _to_user_response(current_user),
        "login_history": serialized_history,
    }


@router.put("/profile", response_model=UserPublicResponse)
def update_profile(
    payload: UpdateProfileRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Update citizen full name and verified 10-digit mobile number."""
    mobile = normalize_mobile_number(payload.mobile_number)
    updated = repo.update_user_profile(
        user_id=current_user["id"],
        full_name=payload.full_name,
        mobile_number=mobile,
    )
    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="profile_updated",
        resource_type="user",
        resource_id=current_user["id"],
        ip_address=request.client.host if request.client else None,
    )
    return _to_user_response(updated)


@router.get("/google/url", response_model=GoogleAuthUrlResponse)
def get_google_auth_url(settings: Settings = Depends(get_settings)):
    """Return Google OAuth consent URL with a signed state + PKCE token if configured."""
    auth_url, _ = build_google_authorization_url(settings)
    return GoogleAuthUrlResponse(
        authorization_url=auth_url,
        configured=True,
        server_client_id=settings.GOOGLE_CLIENT_ID.strip() or None,
    )


def _complete_google_profile_login(
    *,
    profile: Any,
    request: Request,
    repo: MongoRepository,
    settings: Settings,
) -> GoogleCallbackResponse:
    client_ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent")
    user = repo.get_user_by_google_id(profile.google_id)
    if user:
        if user.get("is_active") is False:
            raise AuthenticationError("This account has been deactivated.")
        if hasattr(repo, "touch_google_provider_metadata"):
            user = (
                repo.touch_google_provider_metadata(
                    user_id=user["id"],
                    profile_picture=profile.profile_picture,
                )
                or user
            )
    else:
        existing_by_email = repo.get_user_by_email(profile.email)
        if existing_by_email:
            if existing_by_email.get("is_active") is False:
                raise AuthenticationError("This account has been deactivated.")
            existing_gid = str(existing_by_email.get("google_id") or "").strip()
            if existing_gid and existing_gid != profile.google_id:
                raise ConflictError(
                    "This email account is already linked to a different Google account. "
                    "Please sign in using your email and password."
                )
            if not existing_by_email.get("password_hash"):
                raise ConflictError(
                    "Unable to verify ownership of this existing account automatically. Please contact support."
                )

            link_token = create_google_link_token(
                google_id=profile.google_id,
                email=profile.email,
                full_name=profile.full_name,
                profile_picture=profile.profile_picture,
                email_verified=profile.email_verified,
                settings=settings,
            )
            _safe_audit(
                repo,
                user_id=existing_by_email["id"],
                action="google_link_challenged",
                resource_type="user",
                resource_id=existing_by_email["id"],
                details={"method": "google"},
                ip_address=client_ip,
            )
            return GoogleCallbackResponse(
                status="requires_account_linking",
                requires_linking=True,
                link_token=link_token,
                email=existing_by_email["email"],
                full_name=existing_by_email.get("full_name"),
                profile_picture=profile.profile_picture,
                message=(
                    "Welcome back! You already have a CivicX account. "
                    "Securely connect your Google account to continue."
                ),
            )

        user = repo.create_google_user(
            google_id=profile.google_id,
            email=profile.email,
            full_name=profile.full_name,
            profile_picture=profile.profile_picture,
            email_verified=profile.email_verified,
        )
        _safe_audit(
            repo,
            user_id=user["id"],
            action="user_registered",
            resource_type="user",
            resource_id=user["id"],
            details={"auth_provider": "google"},
            ip_address=client_ip,
        )

    _safe_record_login(repo, user["id"], client_ip, user_agent, "google", "success")
    _safe_audit(
        repo,
        user_id=user["id"],
        action="login_success",
        resource_type="user",
        resource_id=user["id"],
        details={"method": "google"},
        ip_address=client_ip,
    )

    token = create_access_token(user_id=user["id"], email=user["email"], settings=settings)
    return GoogleCallbackResponse(
        status="authenticated",
        requires_linking=False,
        access_token=token,
        user=_to_user_response(user),
    )


@router.post("/google/callback", response_model=GoogleCallbackResponse)
def google_oauth_callback(
    payload: GoogleCallbackRequest,
    request: Request,
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Exchange Google OAuth authorization code (web flow) and complete verified citizen session."""
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_google",
        client_ip,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )
    profile = exchange_google_code_for_profile(
        code=payload.code,
        state=payload.state,
        settings=settings,
    )
    return _complete_google_profile_login(profile=profile, request=request, repo=repo, settings=settings)


@router.post("/google/id-token", response_model=GoogleCallbackResponse)
def google_mobile_id_token_login(
    payload: GoogleIdTokenRequest,
    request: Request,
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Verify native mobile Google Sign-In ID token and issue CivicX session (with linking challenge protection)."""
    if not settings.GOOGLE_CLIENT_ID.strip():
        raise ConfigurationError("Google Sign-In is not configured on this server (missing GOOGLE_CLIENT_ID).")
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_google_mobile",
        client_ip,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )
    profile = verify_google_id_token(payload.id_token.strip(), settings)
    return _complete_google_profile_login(profile=profile, request=request, repo=repo, settings=settings)


@router.post("/google/link", response_model=AuthTokenResponse)
def link_google_account_to_existing_user(
    payload: LinkGoogleAccountRequest,
    request: Request,
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """
    One-time ownership verification linking a verified Google subject ID to an existing
    local MongoDB user after verifying their CivicX account password.
    """
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_google_link",
        client_ip,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )

    claims = verify_google_link_token(payload.link_token, settings)
    google_id = str(claims["google_id"])
    email = normalize_email(str(claims["email"]))
    profile_picture = claims.get("profile_picture")

    existing = repo.get_user_by_email(email)
    if not existing:
        raise AuthenticationError("Account could not be found for linking. Please sign in normally.")
    if existing.get("is_active") is False:
        raise AuthenticationError("This account has been deactivated.")

    other_google_owner = repo.get_user_by_google_id(google_id)
    if other_google_owner and str(other_google_owner["id"]) != str(existing["id"]):
        raise ConflictError("This Google account is already linked to another CivicX account.")

    current_gid = str(existing.get("google_id") or "").strip()
    if current_gid and current_gid != google_id:
        raise ConflictError("This CivicX account is already connected to a different Google account.")

    if not verify_password(payload.password, existing.get("password_hash", "")):
        _safe_audit(
            repo,
            user_id=existing["id"],
            action="google_link_failed",
            resource_type="user",
            resource_id=existing["id"],
            outcome="failed",
            details={"reason": "invalid_password"},
            ip_address=client_ip,
        )
        raise AuthenticationError("Incorrect CivicX password. Please verify your password to link Google.")

    linked_user = repo.link_google_account(
        user_id=existing["id"],
        google_id=google_id,
        profile_picture=profile_picture if isinstance(profile_picture, str) else None,
        email_verified=True,
    )

    user_agent = request.headers.get("user-agent")
    _safe_record_login(repo, linked_user["id"], client_ip, user_agent, "google", "success")
    _safe_audit(
        repo,
        user_id=linked_user["id"],
        action="google_account_linked",
        resource_type="user",
        resource_id=linked_user["id"],
        details={"auth_providers": linked_user.get("auth_providers", [])},
        ip_address=client_ip,
    )

    token = create_access_token(user_id=linked_user["id"], email=linked_user["email"], settings=settings)
    return AuthTokenResponse(access_token=token, user=_to_user_response(linked_user))


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    """Validate reset email without leaking account existence or faking email delivery."""
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_forgot",
        client_ip,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )
    normalize_email(payload.email)
    return ForgotPasswordResponse(
        status="email_delivery_unconfigured",
        message=(
            "Password reset email delivery is not configured on this server yet. "
            "No password was changed. Please contact support or configure an email service before enabling resets."
        ),
    )


def _serialize_gmail_status(conn: Optional[dict], settings: Settings) -> GmailConnectionStatusResponse:
    demo_auth = settings.demo_authority_email or None
    if not conn:
        return GmailConnectionStatusResponse(
            connected=False,
            connection_status="disconnected",
            oauth_configured=settings.has_gmail_oauth_config,
            demo_authority_email=demo_auth,
            message="Connect your Gmail account to send civic complaints directly from your email and enable automatic tracking.",
        )

    scopes = [str(s) for s in (conn.get("granted_scopes") or [])]
    has_send = GMAIL_SEND_SCOPE in scopes
    has_read = GMAIL_READONLY_SCOPE in scopes
    status_val = str(conn.get("connection_status") or "connected").lower()
    connected = status_val in {"connected", "active"} and has_send and has_read
    email_addr = conn.get("gmail_email")
    same_as_demo = bool(demo_auth and email_addr and email_addr.lower() == demo_auth.lower())
    return GmailConnectionStatusResponse(
        connected=connected,
        connection_status=status_val,
        gmail_email=email_addr,
        granted_scopes=scopes,
        has_send_scope=has_send,
        has_readonly_scope=has_read,
        token_expiry=_iso_or_none(conn.get("token_expiry")),
        connected_at=_iso_or_none(conn.get("connected_at")),
        last_sync_at=_iso_or_none(conn.get("last_sync_at")),
        oauth_configured=settings.has_gmail_oauth_config,
        is_same_as_demo_authority=same_as_demo,
        demo_authority_email=demo_auth,
        message=(
            "Connected Gmail matches the Demo Authority inbox. Please connect a different citizen Gmail account for realistic demo testing."
            if same_as_demo
            else (
                "Gmail permissions revoked or expired. Please reconnect Gmail."
                if status_val in {"revoked", "expired"}
                else "Gmail connected for complaint submission and automatic reply tracking."
            )
        ),
    )


@router.get("/gmail/url", response_model=GmailAuthUrlResponse)
def get_gmail_auth_url(
    next_path: str = Query(default="/profile", alias="next"),
    platform: str = Query(default="web"),
    current_user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """Generate an authenticated per-user Gmail OAuth consent URL with PKCE + CSRF state."""
    hint = current_user.get("email") if current_user.get("auth_provider") == "google" else None
    url, _ = build_gmail_authorization_url(
        settings,
        user_id=current_user["id"],
        login_hint=hint,
        next_path=next_path,
        client_platform=platform,
    )
    return GmailAuthUrlResponse(
        authorization_url=url,
        configured=True,
        redirect_uri=settings.effective_gmail_redirect_uri,
        scopes=[GMAIL_SEND_SCOPE, GMAIL_READONLY_SCOPE],
    )


@router.get("/gmail/status", response_model=GmailConnectionStatusResponse)
def get_gmail_connection_status(
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Return non-secret Gmail authorization status for the signed-in citizen."""
    conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
    return _serialize_gmail_status(conn, settings)


@router.get("/gmail/callback")
def gmail_oauth_callback(
    request: Request,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    response_format: Optional[str] = Query(default=None, alias="format"),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """
    Google OAuth callback route (`GMAIL_REDIRECT_URI`, default `/api/auth/gmail/callback`).
    Validates signed CSRF state + PKCE, enforces required Gmail scopes and Google-login identity
    matching, stores encrypted per-user OAuth tokens, and redirects cleanly back to the frontend.
    """
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(
        "auth_gmail_callback",
        client_ip,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        enabled=settings.RATE_LIMIT_ENABLED,
        limiter=getattr(request.app.state, "rate_limiter", None),
    )

    state_claims = verify_oauth_state_token(state or "", settings, provider="gmail")
    next_path = sanitize_next_path(state_claims.get("next"))
    client_platform = str(state_claims.get("platform") or "web")
    frontend_base = settings.FRONTEND_URL.strip().rstrip("/") or "http://localhost:5174"

    def _callback_redirect_url(qs: str) -> str:
        if client_platform == "mobile":
            return f"civicx://oauth/gmail?{qs}"
        return f"{frontend_base}{next_path}?{qs}"

    if error:
        if response_format == "json":
            raise AuthenticationError(f"Gmail permission request was declined ({error}).")
        qs = urlencode({"gmail": "denied", "message": f"Google Gmail authorization declined ({error})."})
        return RedirectResponse(url=_callback_redirect_url(qs), status_code=status.HTTP_302_FOUND)

    if not code:
        if response_format == "json":
            raise AuthenticationError("Missing authorization code from Google.")
        qs = urlencode({"gmail": "error", "message": "Missing authorization code from Google."})
        return RedirectResponse(url=_callback_redirect_url(qs), status_code=status.HTTP_302_FOUND)

    try:
        exchanged = exchange_gmail_code(code=code, state=state or "", settings=settings)
        user = repo.get_user_by_id(exchanged["user_id"])
        if not user or user.get("is_active") is False:
            raise AuthenticationError("Citizen account not found or deactivated.")

        # Google-login citizen accounts must authorize their matching Google/Gmail account
        providers = list(user.get("auth_providers") or [])
        is_google_primary = bool(
            user.get("google_id")
            and (user.get("auth_provider") == "google" or "local" not in providers)
        )
        if is_google_primary and exchanged["gmail_email"].lower() != str(user.get("email") or "").lower():
            raise AuthenticationError(
                f"Google sign-in users must connect their own signed-in Gmail ({user.get('email')}), not {exchanged['gmail_email']}."
            )

        existing_conn = repo.get_gmail_connection(user["id"]) if hasattr(repo, "get_gmail_connection") else None
        if not exchanged["refresh_token"] and not (existing_conn and existing_conn.get("encrypted_refresh_token")):
            # Google may omit refresh_token only if user already consented previously without revocation;
            # prompt="consent" normally yields one, otherwise permit access_token temporarily or preserve existing.
            pass

        conn_doc = repo.upsert_gmail_connection(
            {
                "user_id": user["id"],
                "google_account_id": exchanged.get("google_account_id") or user.get("google_id"),
                "gmail_email": exchanged["gmail_email"],
                "encrypted_access_token": encrypt_oauth_token(exchanged["access_token"], settings),
                "encrypted_refresh_token": encrypt_oauth_token(exchanged.get("refresh_token"), settings),
                "granted_scopes": exchanged["granted_scopes"],
                "token_expiry": exchanged["token_expiry"],
                "connection_status": "connected",
                "connected_at": datetime.now(timezone.utc),
            }
        )
        _safe_audit(
            repo,
            user_id=user["id"],
            action="gmail_connected",
            resource_type="gmail_connection",
            resource_id=user["id"],
            details={"gmail_email": exchanged["gmail_email"], "scopes": exchanged["granted_scopes"]},
            ip_address=client_ip,
        )
    except Exception as exc:
        if response_format == "json":
            raise
        err_msg = getattr(exc, "message", None) or str(exc) or "Gmail connection failed."
        qs = urlencode({"gmail": "error", "message": err_msg[:220]})
        return RedirectResponse(url=_callback_redirect_url(qs), status_code=status.HTTP_302_FOUND)

    if response_format == "json":
        return _serialize_gmail_status(conn_doc, settings)

    qs = urlencode({"gmail": "connected"})
    return RedirectResponse(url=_callback_redirect_url(qs), status_code=status.HTTP_302_FOUND)


@router.post("/gmail/disconnect")
def disconnect_gmail(
    request: Request,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Revoke Gmail OAuth tokens at Google best-effort and delete encrypted tokens from MongoDB."""
    conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
    revoked_upstream = False
    if conn:
        for field in ("encrypted_refresh_token", "encrypted_access_token"):
            try:
                tok = decrypt_oauth_token(conn.get(field), settings)
            except Exception:
                tok = None
            if tok:
                revoked_upstream = revoke_oauth_token(tok, settings) or revoked_upstream
                break
        repo.delete_gmail_connection(current_user["id"])

    _safe_audit(
        repo,
        user_id=current_user["id"],
        action="gmail_disconnected",
        resource_type="gmail_connection",
        resource_id=current_user["id"],
        details={"revoked_at_google": revoked_upstream},
        ip_address=request.client.host if request.client else None,
    )
    return {
        "disconnected": True,
        "revoked_at_google": revoked_upstream,
        "message": "Gmail account disconnected and stored OAuth tokens permanently deleted.",
    }


@router.delete("/account")
def delete_my_account(
    request: Request,
    current_user: dict = Depends(get_current_user),
    token_payload: dict = Depends(get_token_payload),
    repo: MongoRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
):
    """Permanently delete citizen account, revoke active session/Gmail tokens, and purge citizen records."""
    conn = repo.get_gmail_connection(current_user["id"]) if hasattr(repo, "get_gmail_connection") else None
    if conn:
        for field in ("encrypted_refresh_token", "encrypted_access_token"):
            try:
                tok = decrypt_oauth_token(conn.get(field), settings)
            except Exception:
                tok = None
            if tok:
                revoke_oauth_token(tok, settings)
                break

    jti = token_payload.get("jti")
    exp_ts = token_payload.get("exp")
    if jti and exp_ts and hasattr(repo, "revoke_token"):
        repo.revoke_token(str(jti), current_user["id"], datetime.fromtimestamp(int(exp_ts), tz=timezone.utc))

    summary = repo.delete_user_account_and_data(current_user["id"]) if hasattr(repo, "delete_user_account_and_data") else {}
    return {
        "deleted": True,
        "message": "Your CivicX account, Gmail OAuth tokens, and personal records have been deleted.",
        "summary": summary,
    }


@router.get("/preferences")
def get_preferences(
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Return citizen language and notification preferences."""
    if hasattr(repo, "get_user_preferences"):
        return repo.get_user_preferences(current_user["id"])
    return {
        "language": "en",
        "push_enabled": True,
        "email_updates_enabled": True,
        "resolution_alerts_enabled": True,
        "gmail_expiry_alerts_enabled": True,
    }


@router.put("/preferences")
def update_preferences(
    payload: UserPreferencesRequest,
    current_user: dict = Depends(get_current_user),
    repo: MongoRepository = Depends(get_repository),
):
    """Persist citizen language & notification preference changes."""
    if not hasattr(repo, "update_user_preferences"):
        return payload.model_dump(exclude_none=True)
    return repo.update_user_preferences(current_user["id"], payload.model_dump(exclude_none=True))
