import base64
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
import html
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ConfigurationError, ExternalServiceError
from app.core.security import (
    create_oauth_state_token,
    decrypt_oauth_token,
    encrypt_oauth_token,
    generate_pkce_pair,
    verify_oauth_state_token,
)

logger = logging.getLogger(__name__)

GOOGLE_OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_OAUTH_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"

GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_OAUTH_SCOPES = (
    GMAIL_SEND_SCOPE,
    GMAIL_READONLY_SCOPE,
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
)
_SAFE_NEXT_PATHS = {"/profile", "/report", "/complaints", "/dashboard"}

_TAG_RE = re.compile(r"<[^>]+>")
_QUOTED_SPLIT_PATTERNS = (
    re.compile(r"\r?\nOn\s.+?\swrote:\s*\r?\n", re.IGNORECASE | re.DOTALL),
    re.compile(r"\r?\n-{2,}\s*Original Message\s*-{2,}", re.IGNORECASE),
    re.compile(r"\r?\nFrom:\s.+?\r?\nSent:\s", re.IGNORECASE | re.DOTALL),
)


@dataclass
class ParsedGmailMessage:
    gmail_message_id: str
    gmail_thread_id: str = ""
    rfc_message_id: str = ""
    in_reply_to: str = ""
    references: str = ""
    sender: str = ""
    recipient: str = ""
    subject: str = ""
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    snippet: str = ""
    body_text: str = ""
    latest_reply_text: str = ""
    authentication_results: str = ""
    label_ids: List[str] = field(default_factory=list)
    is_simulated_demo: bool = False
    owner_user_id: Optional[str] = None
    owner_gmail_email: Optional[str] = None


def extract_latest_reply_text(raw_body: str) -> str:
    """Strip quoted email history and signature noise to isolate the newest meaningful reply."""
    text = str(raw_body or "").strip()
    if not text:
        return ""
    for pat in _QUOTED_SPLIT_PATTERNS:
        parts = pat.split(text, maxsplit=1)
        if parts:
            text = parts[0].strip()
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(">")]
    return "\n".join(lines).strip()


def _decode_b64url(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")
    except Exception:
        return ""


def _extract_body_from_payload(payload: Dict[str, Any]) -> str:
    mime = str(payload.get("mimeType") or "").lower()
    body = payload.get("body") or {}
    if mime == "text/plain" and body.get("data"):
        return _decode_b64url(str(body["data"]))
    parts = payload.get("parts") or []
    plain_chunks: List[str] = []
    html_chunks: List[str] = []
    for part in parts:
        part_mime = str(part.get("mimeType") or "").lower()
        if part_mime == "text/plain" and (part.get("body") or {}).get("data"):
            plain_chunks.append(_decode_b64url(str(part["body"]["data"])))
        elif part_mime == "text/html" and (part.get("body") or {}).get("data"):
            raw_html = _decode_b64url(str(part["body"]["data"]))
            html_chunks.append(html.unescape(_TAG_RE.sub(" ", raw_html)))
        elif part.get("parts"):
            nested = _extract_body_from_payload(part)
            if nested:
                plain_chunks.append(nested)
    if plain_chunks:
        return "\n".join(plain_chunks).strip()
    if html_chunks:
        return "\n".join(" ".join(c.split()) for c in html_chunks).strip()
    if body.get("data"):
        raw = _decode_b64url(str(body["data"]))
        return html.unescape(_TAG_RE.sub(" ", raw)).strip() if mime == "text/html" else raw.strip()
    return ""


def parse_gmail_api_message(raw_msg: Dict[str, Any]) -> ParsedGmailMessage:
    """Parse a Gmail REST API `format=full` message into structured, sanitized metadata."""
    payload = raw_msg.get("payload") or {}
    headers_list = payload.get("headers") or []
    headers: Dict[str, str] = {}
    for h in headers_list:
        name = str(h.get("name") or "").lower().strip()
        if name and name not in headers:
            headers[name] = str(h.get("value") or "").strip()

    received_dt = datetime.now(timezone.utc)
    if headers.get("date"):
        try:
            parsed_dt = parsedate_to_datetime(headers["date"])
            if parsed_dt.tzinfo is None:
                parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
            received_dt = parsed_dt.astimezone(timezone.utc)
        except Exception:
            pass
    elif raw_msg.get("internalDate"):
        try:
            received_dt = datetime.fromtimestamp(int(raw_msg["internalDate"]) / 1000.0, tz=timezone.utc)
        except Exception:
            pass

    body_text = _extract_body_from_payload(payload)
    if not body_text:
        body_text = html.unescape(str(raw_msg.get("snippet") or ""))

    return ParsedGmailMessage(
        gmail_message_id=str(raw_msg.get("id") or ""),
        gmail_thread_id=str(raw_msg.get("threadId") or ""),
        rfc_message_id=headers.get("message-id", ""),
        in_reply_to=headers.get("in-reply-to", ""),
        references=headers.get("references", ""),
        sender=headers.get("from", ""),
        recipient=headers.get("to", ""),
        subject=headers.get("subject", ""),
        received_at=received_dt,
        snippet=html.unescape(str(raw_msg.get("snippet") or "")),
        body_text=body_text,
        latest_reply_text=extract_latest_reply_text(body_text),
        authentication_results=headers.get("authentication-results", ""),
        label_ids=[str(lbl) for lbl in (raw_msg.get("labelIds") or [])],
    )


class GmailService:
    """REST client for CivicX's dedicated service Gmail account (never citizen personal inboxes)."""

    def __init__(self, settings: Settings, http_client: Optional[Any] = None) -> None:
        self._settings = settings
        self._http = http_client or httpx

    def ensure_oauth_configured(self) -> None:
        if not self._settings.has_gmail_oauth_config:
            raise ConfigurationError(
                "Gmail OAuth credentials are not configured "
                "(GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REDIRECT_URI)."
            )

    def ensure_configured(self) -> None:
        if not self._settings.has_gmail_oauth_config:
            raise ConfigurationError(
                "Gmail OAuth credentials are not configured "
                "(GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REDIRECT_URI)."
            )

    def refresh_access_token(self, refresh_token: Optional[str] = None) -> str:
        """Refresh a Gmail OAuth access token given a decrypted per-user refresh token."""
        self.ensure_oauth_configured()
        token_value = str(refresh_token or self._settings.GMAIL_REFRESH_TOKEN or "").strip()
        if not token_value:
            raise AuthenticationError("Gmail refresh token is missing. Please connect your Gmail account.")
        try:
            resp = self._http.post(
                GOOGLE_OAUTH_TOKEN_URL,
                data={
                    "client_id": self._settings.GMAIL_CLIENT_ID.strip(),
                    "client_secret": self._settings.GMAIL_CLIENT_SECRET.strip(),
                    "refresh_token": token_value,
                    "grant_type": "refresh_token",
                },
                timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 15.0),
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"Failed to contact Google OAuth token endpoint ({type(exc).__name__}).") from exc

        try:
            data = resp.json()
        except ValueError:
            data = {}

        if resp.status_code in {400, 401}:
            err_code = str(data.get("error") or "")
            if "invalid_grant" in err_code.lower():
                raise AuthenticationError("Gmail refresh token expired or revoked. Please reconnect Gmail.")
            raise AuthenticationError("Gmail OAuth credentials rejected by Google.")
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail token refresh failed (HTTP {resp.status_code}).")

        token = str(data.get("access_token") or "").strip()
        if not token:
            raise ExternalServiceError("Gmail token refresh did not return an access_token.")
        return token

    def refresh_user_access_token(
        self,
        connection: Dict[str, Any],
        repo: Any,
    ) -> str:
        """Return a valid per-user Gmail access token, refreshing & persisting encrypted updates when needed."""
        self.ensure_oauth_configured()
        user_id = str(connection.get("user_id") or "")
        status_val = str(connection.get("connection_status") or "").lower()
        if status_val in {"disconnected", "revoked"}:
            raise AuthenticationError("Your Gmail connection is disconnected or revoked. Please reconnect Gmail.")

        now = datetime.now(timezone.utc)
        access_token = decrypt_oauth_token(connection.get("encrypted_access_token"), self._settings)
        expiry = connection.get("token_expiry")
        if isinstance(expiry, str):
            try:
                expiry = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            except ValueError:
                expiry = None
        if isinstance(expiry, datetime):
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if access_token and expiry > (now + timedelta(seconds=90)):
                return access_token

        refresh_tok = decrypt_oauth_token(connection.get("encrypted_refresh_token"), self._settings)
        if not refresh_tok:
            if access_token and expiry is None:
                return access_token
            if hasattr(repo, "update_gmail_connection_tokens") and user_id:
                repo.update_gmail_connection_tokens(user_id, {"connection_status": "expired"})
            raise AuthenticationError("Gmail authorization expired and no refresh token is stored. Please reconnect Gmail.")

        try:
            resp = self._http.post(
                GOOGLE_OAUTH_TOKEN_URL,
                data={
                    "client_id": self._settings.GMAIL_CLIENT_ID.strip(),
                    "client_secret": self._settings.GMAIL_CLIENT_SECRET.strip(),
                    "refresh_token": refresh_tok,
                    "grant_type": "refresh_token",
                },
                timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 15.0),
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"Failed to contact Google OAuth token endpoint ({type(exc).__name__}).") from exc

        try:
            data = resp.json()
        except ValueError:
            data = {}

        if resp.status_code in {400, 401}:
            err_code = str(data.get("error") or "").lower()
            new_status = "revoked" if "invalid_grant" in err_code else "expired"
            if hasattr(repo, "update_gmail_connection_tokens") and user_id:
                repo.update_gmail_connection_tokens(user_id, {"connection_status": new_status})
            raise AuthenticationError("Gmail authorization expired or revoked. Please reconnect Gmail.")
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail token refresh failed (HTTP {resp.status_code}).")

        new_access = str(data.get("access_token") or "").strip()
        if not new_access:
            raise ExternalServiceError("Gmail token refresh did not return an access_token.")

        expires_in = int(data.get("expires_in") or 3600)
        new_expiry = now + timedelta(seconds=max(60, expires_in))
        updates: Dict[str, Any] = {
            "encrypted_access_token": encrypt_oauth_token(new_access, self._settings),
            "token_expiry": new_expiry,
            "connection_status": "connected",
        }
        rotated_refresh = str(data.get("refresh_token") or "").strip()
        if rotated_refresh:
            updates["encrypted_refresh_token"] = encrypt_oauth_token(rotated_refresh, self._settings)
        if hasattr(repo, "update_gmail_connection_tokens") and user_id:
            repo.update_gmail_connection_tokens(user_id, updates)
        return new_access

    def list_messages(
        self,
        access_token: str,
        *,
        query: str = "CIVICX-",
        max_results: int = 25,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"q": query, "maxResults": max_results}
        if page_token:
            params["pageToken"] = page_token
        resp = self._http.get(
            f"{GMAIL_API_BASE}/messages",
            params=params,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 20.0),
        )
        if resp.status_code == 401:
            raise AuthenticationError("Gmail access token expired or unauthorized.")
        if resp.status_code == 429:
            raise ExternalServiceError("Gmail API quota limit reached.", status_code=429)
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail list messages failed (HTTP {resp.status_code}).")
        return resp.json()

    def list_history(
        self,
        access_token: str,
        *,
        start_history_id: str,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"startHistoryId": start_history_id, "historyTypes": "messageAdded"}
        if page_token:
            params["pageToken"] = page_token
        resp = self._http.get(
            f"{GMAIL_API_BASE}/history",
            params=params,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 20.0),
        )
        if resp.status_code == 404:
            # historyId too old -> caller falls back to filtered list_messages
            return {"history_expired": True, "history": []}
        if resp.status_code == 401:
            raise AuthenticationError("Gmail access token expired or unauthorized.")
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail history sync failed (HTTP {resp.status_code}).")
        return resp.json()

    def get_message(self, access_token: str, message_id: str) -> ParsedGmailMessage:
        resp = self._http.get(
            f"{GMAIL_API_BASE}/messages/{message_id}",
            params={"format": "full"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 20.0),
        )
        if resp.status_code == 401:
            raise AuthenticationError("Gmail access token expired or unauthorized.")
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail get message failed (HTTP {resp.status_code}).")
        return parse_gmail_api_message(resp.json())

    def get_profile_history_id(self, access_token: str) -> Optional[str]:
        resp = self._http.get(
            f"{GMAIL_API_BASE}/profile",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 15.0),
        )
        if resp.status_code == 200:
            return str(resp.json().get("historyId") or "") or None
        return None

    def send_mime_message(
        self,
        access_token: str,
        message: EmailMessage,
        *,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        body: Dict[str, Any] = {"raw": encoded}
        if thread_id:
            body["threadId"] = thread_id
        resp = self._http.post(
            f"{GMAIL_API_BASE}/messages/send",
            json=body,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 20.0),
        )
        if resp.status_code == 401:
            raise AuthenticationError("Gmail send token unauthorized or missing gmail.send scope.")
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail API send failed (HTTP {resp.status_code}).")
        return resp.json()

    def get_thread(self, access_token: str, thread_id: str) -> List[ParsedGmailMessage]:
        """Fetch ONLY messages belonging to a single complaint Gmail thread."""
        cleaned_tid = str(thread_id or "").strip()
        if not cleaned_tid:
            return []
        resp = self._http.get(
            f"{GMAIL_API_BASE}/threads/{cleaned_tid}",
            params={"format": "full"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(self._settings.HTTP_TIMEOUT_SECONDS, 20.0),
        )
        if resp.status_code == 404:
            return []
        if resp.status_code == 401:
            raise AuthenticationError("Gmail access token expired or unauthorized.")
        if resp.status_code == 429:
            raise ExternalServiceError("Gmail API quota limit reached.", status_code=429)
        if resp.status_code >= 400:
            raise ExternalServiceError(f"Gmail thread fetch failed (HTTP {resp.status_code}).")
        payload = resp.json() or {}
        raw_messages = payload.get("messages") or []
        return [parse_gmail_api_message(m) for m in raw_messages if isinstance(m, dict)]


def sanitize_next_path(next_path: Optional[str]) -> str:
    candidate = str(next_path or "/profile").strip()
    if candidate in _SAFE_NEXT_PATHS:
        return candidate
    if candidate.startswith("/") and not candidate.startswith("//") and ":" not in candidate and "?" not in candidate:
        return candidate
    return "/profile"


def build_gmail_authorization_url(
    settings: Settings,
    *,
    user_id: str,
    login_hint: Optional[str] = None,
    next_path: Optional[str] = None,
    client_platform: str = "web",
) -> Tuple[str, str]:
    """Build Google OAuth consent URL for per-user Gmail send + readonly authorization with PKCE & CSRF state."""
    if not settings.has_gmail_oauth_config:
        raise ConfigurationError(
            "Per-user Gmail OAuth is not configured on this server (missing GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET)."
        )
    verifier, challenge = generate_pkce_pair()
    safe_next = sanitize_next_path(next_path)
    safe_platform = "mobile" if str(client_platform or "").strip().lower() == "mobile" else "web"
    state = create_oauth_state_token(
        settings=settings,
        provider="gmail",
        pkce_verifier=verifier,
        user_id=str(user_id),
        next_path=safe_next,
        client_platform=safe_platform,
    )
    params = {
        "client_id": settings.GMAIL_CLIENT_ID.strip(),
        "redirect_uri": settings.effective_gmail_redirect_uri,
        "response_type": "code",
        "scope": " ".join(GMAIL_OAUTH_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if login_hint and "@" in login_hint:
        params["login_hint"] = login_hint.strip()
    return f"{GOOGLE_OAUTH_AUTH_URL}?{urlencode(params)}", state


def exchange_gmail_code(
    *,
    code: str,
    state: str,
    settings: Settings,
    http_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Exchange Gmail OAuth authorization code with PKCE + CSRF state verification and scope enforcement."""
    if not settings.has_gmail_oauth_config:
        raise ConfigurationError("Per-user Gmail OAuth is not configured on this server.")
    state_claims = verify_oauth_state_token(state, settings, provider="gmail")
    user_id = str(state_claims.get("uid") or "").strip()
    if not user_id:
        raise AuthenticationError("Gmail OAuth state is missing citizen user binding.")

    token_payload: Dict[str, str] = {
        "code": code.strip(),
        "client_id": settings.GMAIL_CLIENT_ID.strip(),
        "client_secret": settings.GMAIL_CLIENT_SECRET.strip(),
        "redirect_uri": settings.effective_gmail_redirect_uri,
        "grant_type": "authorization_code",
    }
    if state_claims.get("pkce_verifier"):
        token_payload["code_verifier"] = str(state_claims["pkce_verifier"])

    client = http_client or httpx
    try:
        token_resp = client.post(
            GOOGLE_OAUTH_TOKEN_URL,
            data=token_payload,
            timeout=min(settings.HTTP_TIMEOUT_SECONDS, 15.0),
        )
    except httpx.HTTPError as exc:
        raise ExternalServiceError(f"Failed to contact Google OAuth token endpoint ({type(exc).__name__}).") from exc

    if token_resp.status_code != 200:
        raise AuthenticationError("Google rejected the Gmail authorization code. Please try connecting again.")

    token_data = token_resp.json() or {}
    access_token = str(token_data.get("access_token") or "").strip()
    refresh_token = str(token_data.get("refresh_token") or "").strip()
    if not access_token:
        raise AuthenticationError("Google OAuth did not return an access token for Gmail.")

    raw_scope = str(token_data.get("scope") or "").strip()
    granted_scopes = [s for s in raw_scope.split() if s]
    if GMAIL_SEND_SCOPE not in granted_scopes or GMAIL_READONLY_SCOPE not in granted_scopes:
        raise AuthenticationError(
            "Both Gmail send (gmail.send) and read-only (gmail.readonly) permissions are required."
        )

    gmail_email = ""
    google_account_id = ""
    try:
        userinfo_resp = client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=min(settings.HTTP_TIMEOUT_SECONDS, 10.0),
        )
        if userinfo_resp.status_code == 200:
            uinfo = userinfo_resp.json() or {}
            gmail_email = str(uinfo.get("email") or "").strip().lower()
            google_account_id = str(uinfo.get("sub") or "").strip()
    except httpx.HTTPError:
        pass

    if not gmail_email:
        try:
            prof_resp = client.get(
                f"{GMAIL_API_BASE}/profile",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=min(settings.HTTP_TIMEOUT_SECONDS, 10.0),
            )
            if prof_resp.status_code == 200:
                gmail_email = str((prof_resp.json() or {}).get("emailAddress") or "").strip().lower()
        except httpx.HTTPError:
            pass

    if not gmail_email or "@" not in gmail_email:
        raise AuthenticationError("Could not verify the connected Gmail email address from Google.")

    expires_in = int(token_data.get("expires_in") or 3600)
    token_expiry = datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in))
    return {
        "user_id": user_id,
        "next_path": sanitize_next_path(state_claims.get("next")),
        "client_platform": str(state_claims.get("platform") or "web"),
        "gmail_email": gmail_email,
        "google_account_id": google_account_id,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "granted_scopes": granted_scopes,
        "token_expiry": token_expiry,
    }


def revoke_oauth_token(token: Optional[str], settings: Settings, http_client: Optional[Any] = None) -> bool:
    """Best-effort Google OAuth token revocation when a citizen disconnects Gmail or deletes their account."""
    cleaned = str(token or "").strip()
    if not cleaned:
        return False
    client = http_client or httpx
    try:
        resp = client.post(
            GOOGLE_OAUTH_REVOKE_URL,
            params={"token": cleaned},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=min(settings.HTTP_TIMEOUT_SECONDS, 10.0),
        )
        return resp.status_code in {200, 400}
    except Exception:
        return False
