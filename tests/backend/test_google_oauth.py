from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlparse

from google.oauth2 import id_token as google_id_token
import httpx
import jwt

from app.core.security import create_oauth_state_token
from tests.qa_helpers import create_qa_client, register_user_and_headers


def _google_configured(qa_settings):
    return qa_settings.model_copy(
        update={
            "GOOGLE_CLIENT_ID": "test-google-client-id.apps.googleusercontent.com",
            "GOOGLE_CLIENT_SECRET": "test-google-client-secret",
            "GOOGLE_REDIRECT_URI": "http://localhost:5174/auth/google/callback",
        }
    )


def test_google_auth_url_returns_503_when_credentials_missing(qa_settings, qa_repo, qa_rag):
    settings = qa_settings.model_copy(
        update={
            "GOOGLE_CLIENT_ID": "",
            "GOOGLE_CLIENT_SECRET": "",
            "GOOGLE_REDIRECT_URI": "",
        }
    )
    with create_qa_client(settings, qa_repo, qa_rag) as client:
        resp = client.get("/api/auth/google/url")
        assert resp.status_code == 503
        assert "not configured" in resp.json()["message"].lower()

        cb = client.post("/api/auth/google/callback", json={"code": "abc", "state": "xyz"})
        assert cb.status_code == 503
        assert "not configured" in cb.json()["message"].lower()


def test_google_auth_url_and_state_token_generation(qa_settings, qa_repo, qa_rag):
    settings = _google_configured(qa_settings)
    with create_qa_client(settings, qa_repo, qa_rag) as client:
        resp = client.get("/api/auth/google/url")
        assert resp.status_code == 200
        body = resp.json()
        assert body["configured"] is True

        parsed = urlparse(body["authorization_url"])
        assert parsed.scheme == "https"
        assert parsed.netloc == "accounts.google.com"
        qs = parse_qs(parsed.query)
        assert qs["client_id"] == [settings.GOOGLE_CLIENT_ID]
        assert qs["redirect_uri"] == [settings.GOOGLE_REDIRECT_URI]
        assert qs["response_type"] == ["code"]
        assert "openid" in qs["scope"][0]
        assert qs["state"][0]


def test_google_callback_rejects_invalid_or_expired_state(qa_settings, qa_repo, qa_rag):
    settings = _google_configured(qa_settings)
    with create_qa_client(settings, qa_repo, qa_rag) as client:
        bad = client.post("/api/auth/google/callback", json={"code": "auth-code", "state": "tampered"})
        assert bad.status_code == 401

        expired_state = jwt.encode(
            {
                "provider": "google",
                "nonce": "n1",
                "iat": int((datetime.now(timezone.utc) - timedelta(minutes=20)).timestamp()),
                "exp": int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp()),
                "type": "oauth_state",
            },
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        expired = client.post("/api/auth/google/callback", json={"code": "auth-code", "state": expired_state})
        assert expired.status_code == 401


def test_google_callback_creates_user_signs_in_and_prevents_duplicates(
    qa_settings, qa_repo, qa_rag, monkeypatch
):
    settings = _google_configured(qa_settings)

    fake_token_resp = MagicMock()
    fake_token_resp.status_code = 200
    fake_token_resp.json.return_value = {"id_token": "mock.google.id.token", "access_token": "ga"}
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_token_resp)
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda token, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "sub": "google-sub-123456",
            "email": "GoogleCitizen@Example.com",
            "email_verified": True,
            "name": "Google Citizen",
            "picture": "https://lh3.googleusercontent.com/a/photo",
        },
    )

    with create_qa_client(settings, qa_repo, qa_rag) as client:
        state1 = create_oauth_state_token(settings, provider="google")
        first = client.post("/api/auth/google/callback", json={"code": "code-1", "state": state1})
        assert first.status_code == 200
        body1 = first.json()
        assert body1["access_token"]
        assert body1["user"]["email"] == "googlecitizen@example.com"
        assert body1["user"]["full_name"] == "Google Citizen"
        assert body1["user"]["auth_provider"] == "google"
        assert body1["user"]["email_verified"] is True
        assert body1["user"]["mobile"] is None
        assert body1["user"]["profile_picture"] == "https://lh3.googleusercontent.com/a/photo"
        assert len(qa_repo.users) == 1

        stored_doc = next(iter(qa_repo.users.values()))
        assert "password_hash" not in stored_doc
        assert stored_doc["google_id"] == "google-sub-123456"

        # Signing in again reuses existing Google account without duplicate user creation
        state2 = create_oauth_state_token(settings, provider="google")
        second = client.post("/api/auth/google/callback", json={"code": "code-2", "state": state2})
        assert second.status_code == 200
        assert second.json()["user"]["id"] == body1["user"]["id"]
        assert len(qa_repo.users) == 1

        # Password login against a passwordless Google account fails safely with generic message
        pw_attempt = client.post(
            "/api/auth/login",
            json={"email": "googlecitizen@example.com", "password": "AnyPassword123"},
        )
        assert pw_attempt.status_code == 401
        assert pw_attempt.json()["message"] == "Invalid email or password."


def test_google_callback_requires_ownership_verification_and_links_existing_local_account(
    qa_settings, qa_repo, qa_rag, monkeypatch
):
    settings = _google_configured(qa_settings)

    fake_token_resp = MagicMock()
    fake_token_resp.status_code = 200
    fake_token_resp.json.return_value = {"id_token": "mock.google.id.token"}
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_token_resp)
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda token, req, aud: {
            "iss": "accounts.google.com",
            "aud": aud,
            "sub": "google-sub-linked-999",
            "email": "existing@example.com",
            "email_verified": True,
            "name": "Google Override Name",
            "picture": "https://lh3.googleusercontent.com/a/linked-avatar",
        },
    )

    with create_qa_client(settings, qa_repo, qa_rag) as client:
        local_headers, _ = register_user_and_headers(
            client,
            email="existing@example.com",
            password="LocalPassword@2026",
            full_name="Citizen Local",
            mobile="9876543210",
        )
        local_user = qa_repo.get_user_by_email("existing@example.com")
        assert local_user is not None
        original_uid = local_user["id"]
        original_pw_hash = local_user["password_hash"]
        original_created_at = local_user["created_at"]

        # Seed existing complaint & Cloudinary reference owned by this citizen
        qa_repo.insert_complaint(
            {
                "internal_complaint_id": "OCR-LINK-1",
                "user_id": original_uid,
                "government_id": "SW-OLD-1",
                "authority_id": "swachhata_mohua",
                "authority_name": "Swachhata (MoHUA)",
                "sector": "garbage",
                "category_id": "3",
                "category_name": "Garbage Dump",
                "submission_method": "official_api",
                "submission_result": {"success": True, "message": "Submitted"},
                "status": "Submitted",
                "image_url": "https://res.cloudinary.com/demo/image/upload/civicx/old.jpg",
                "image_hash": "hash-old",
                "image_evidence_status": "SAVED",
                "latitude": 16.5,
                "longitude": 80.6,
                "address": "MG Road",
                "severity": "HIGH",
                "confidence": 0.9,
                "visual_evidence": ["Garbage"],
                "formal_description": "Pre-existing complaint before Google link.",
                "public_safety_impact": "Sanitation hazard.",
                "action_required": "Clear dump.",
                "rag_sources": [],
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        # 1. Google login against existing local email challenges ownership instead of dead-ending or auto-linking
        state = create_oauth_state_token(settings, provider="google")
        challenge = client.post("/api/auth/google/callback", json={"code": "code-x", "state": state})
        assert challenge.status_code == 200
        c_body = challenge.json()
        assert c_body["status"] == "requires_account_linking"
        assert c_body["requires_linking"] is True
        assert c_body["access_token"] is None
        assert "already have a civicx account" in c_body["message"].lower()
        assert c_body["link_token"]

        still_unlinked = qa_repo.get_user_by_email("existing@example.com")
        assert still_unlinked is not None
        assert still_unlinked["google_id"] is None
        assert still_unlinked["auth_providers"] == ["local"]

        # 2. Wrong CivicX password must NOT link the account
        bad_pw = client.post(
            "/api/auth/google/link",
            json={"link_token": c_body["link_token"], "password": "WrongPassword@999"},
        )
        assert bad_pw.status_code == 401
        assert "incorrect civicx password" in bad_pw.json()["message"].lower()
        assert qa_repo.get_user_by_email("existing@example.com")["google_id"] is None

        # 3. Tampered link token must be rejected
        bad_tok = client.post(
            "/api/auth/google/link",
            json={"link_token": "tampered.token", "password": "LocalPassword@2026"},
        )
        assert bad_tok.status_code == 401

        # 4. Valid password completes one-time linking atomically & preserves all user fields
        linked_resp = client.post(
            "/api/auth/google/link",
            json={"link_token": c_body["link_token"], "password": "LocalPassword@2026"},
        )
        assert linked_resp.status_code == 200
        l_body = linked_resp.json()
        assert l_body["access_token"]
        assert l_body["user"]["id"] == original_uid
        assert l_body["user"]["full_name"] == "Citizen Local"
        assert l_body["user"]["mobile_number"] == "9876543210"
        assert l_body["user"]["auth_providers"] == ["local", "google"]
        assert "password_hash" not in l_body["user"]

        stored_after = qa_repo.get_user_by_email("existing@example.com")
        assert stored_after is not None
        assert stored_after["id"] == original_uid
        assert stored_after["google_id"] == "google-sub-linked-999"
        assert stored_after["password_hash"] == original_pw_hash
        assert stored_after["created_at"] == original_created_at
        assert stored_after["profile_picture"] == "https://lh3.googleusercontent.com/a/linked-avatar"
        assert stored_after["auth_providers"] == ["local", "google"]

        # 5. Subsequent Google login works directly without asking for password again
        state2 = create_oauth_state_token(settings, provider="google")
        direct_google = client.post("/api/auth/google/callback", json={"code": "code-y", "state": state2})
        assert direct_google.status_code == 200
        d_body = direct_google.json()
        assert d_body["status"] == "authenticated"
        assert d_body["requires_linking"] is False
        assert d_body["user"]["id"] == original_uid
        assert d_body["user"]["full_name"] == "Citizen Local"

        # 6. Existing email/password login still works seamlessly
        local_login = client.post(
            "/api/auth/login",
            json={"email": "existing@example.com", "password": "LocalPassword@2026"},
        )
        assert local_login.status_code == 200
        assert local_login.json()["user"]["id"] == original_uid
        assert local_login.json()["user"]["auth_providers"] == ["local", "google"]

        # 7. Pre-existing complaint & Cloudinary image remain accessible via Google JWT
        google_headers = {"Authorization": f"Bearer {d_body['access_token']}"}
        complaints_resp = client.get("/api/complaints", headers=google_headers)
        assert complaints_resp.status_code == 200
        assert complaints_resp.json()["complaints"][0]["internal_complaint_id"] == "OCR-LINK-1"
        assert "res.cloudinary.com/demo" in complaints_resp.json()["complaints"][0]["image_url"]
        assert local_headers != {}


def test_google_link_prevents_duplicate_google_id_and_rejects_disabled_account(
    qa_settings, qa_repo, qa_rag
):
    from app.core.security import create_google_link_token

    settings = _google_configured(qa_settings)
    with create_qa_client(settings, qa_repo, qa_rag) as client:
        register_user_and_headers(client, email="first@example.com", password="FirstPass@2026")
        register_user_and_headers(client, email="second@example.com", password="SecondPass@2026")

        tok1 = create_google_link_token(
            google_id="shared-google-sub",
            email="first@example.com",
            full_name="First",
            profile_picture=None,
            email_verified=True,
            settings=settings,
        )
        first_link = client.post(
            "/api/auth/google/link",
            json={"link_token": tok1, "password": "FirstPass@2026"},
        )
        assert first_link.status_code == 200

        # Trying to bind the same google_id to another account must fail with 409
        tok2 = create_google_link_token(
            google_id="shared-google-sub",
            email="second@example.com",
            full_name="Second",
            profile_picture=None,
            email_verified=True,
            settings=settings,
        )
        dup_link = client.post(
            "/api/auth/google/link",
            json={"link_token": tok2, "password": "SecondPass@2026"},
        )
        assert dup_link.status_code == 409

        # Disabled account rejection during linking
        second_user = qa_repo.get_user_by_email("second@example.com")
        qa_repo.users[second_user["id"]]["is_active"] = False
        tok3 = create_google_link_token(
            google_id="fresh-google-sub",
            email="second@example.com",
            full_name="Second",
            profile_picture=None,
            email_verified=True,
            settings=settings,
        )
        disabled_link = client.post(
            "/api/auth/google/link",
            json={"link_token": tok3, "password": "SecondPass@2026"},
        )
        assert disabled_link.status_code == 401


def test_migration_004_backfills_auth_providers_and_mongodb_link_atomic(qa_settings):
    from app.database.migrations.manager import _migration_004_users_auth_providers_backfill

    class FakeCollection:
        def __init__(self, docs):
            self.docs = docs

        def find(self, query):
            return list(self.docs)

        def update_one(self, filter_q, update_q):
            for doc in self.docs:
                if doc["_id"] == filter_q["_id"]:
                    doc.update(update_q.get("$set", {}))

    docs = [
        {"_id": "u1", "email": "a@example.com", "password_hash": "hash1", "auth_provider": "local"},
        {"_id": "u2", "email": "b@example.com", "google_id": "g-2", "auth_provider": "google"},
        {"_id": "u3", "email": "c@example.com", "password_hash": "hash3", "google_id": "g-3"},
    ]
    res = _migration_004_users_auth_providers_backfill({"users": FakeCollection(docs)}, qa_settings)
    assert res["users_updated"] == 3
    assert docs[0]["auth_providers"] == ["local"]
    assert docs[1]["auth_providers"] == ["google"]
    assert docs[2]["auth_providers"] == ["local", "google"]
    # Existing password hashes and IDs strictly preserved
    assert docs[0]["password_hash"] == "hash1"
    assert docs[2]["password_hash"] == "hash3"


def test_google_callback_rejects_unverified_google_email(
    qa_settings, qa_repo, qa_rag, monkeypatch
):
    settings = _google_configured(qa_settings)

    fake_token_resp = MagicMock()
    fake_token_resp.status_code = 200
    fake_token_resp.json.return_value = {"id_token": "mock.google.id.token"}
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_token_resp)
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda token, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "sub": "google-sub-unverified",
            "email": "unverified@example.com",
            "email_verified": False,
            "name": "Unverified",
        },
    )

    with create_qa_client(settings, qa_repo, qa_rag) as client:
        state = create_oauth_state_token(settings, provider="google")
        resp = client.post("/api/auth/google/callback", json={"code": "code-u", "state": state})
        assert resp.status_code == 401
        assert "verified" in resp.json()["message"].lower()
        assert len(qa_repo.users) == 0


def test_forgot_password_endpoint_validates_email_and_reports_honest_status(qa_client):
    bad = qa_client.post("/api/auth/forgot-password", json={"email": "not-an-email"})
    assert bad.status_code == 422

    ok = qa_client.post("/api/auth/forgot-password", json={"email": "citizen@example.com"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "email_delivery_unconfigured"
    assert "not configured" in body["message"].lower()


def test_default_cors_origins_cover_civicx_port_5174():
    from app.core.config import Settings

    defaults = Settings(_env_file=None)
    assert "http://localhost:5174" in defaults.cors_origins_list
    assert "http://127.0.0.1:5174" in defaults.cors_origins_list
    assert "http://localhost:5173" not in defaults.cors_origins_list
