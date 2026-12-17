from datetime import datetime, timedelta, timezone
import jwt

from tests.qa_helpers import create_qa_client, register_user_and_headers


def test_register_success_and_duplicate_conflict(qa_client):
    resp = qa_client.post(
        "/api/auth/register",
        json={
            "full_name": "Ananya Rao",
            "mobile_number": "+91 9876543210",
            "email": "Ananya@Example.com",
            "password": "StrongPassword@1",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "ananya@example.com"
    assert body["user"]["mobile_number"] == "9876543210"
    assert "password_hash" not in body["user"]

    dup = qa_client.post(
        "/api/auth/register",
        json={
            "full_name": "Ananya Rao",
            "mobile_number": "9876543210",
            "email": "ananya@example.com",
            "password": "StrongPassword@1",
        },
    )
    assert dup.status_code == 409


def test_register_validation_errors(qa_client):
    # Whitespace-only name
    bad_name = qa_client.post(
        "/api/auth/register",
        json={"full_name": "   ", "mobile_number": "9876543210", "email": "a@b.com", "password": "Password123"},
    )
    assert bad_name.status_code == 422

    # Invalid mobile
    bad_mobile = qa_client.post(
        "/api/auth/register",
        json={"full_name": "Valid User", "mobile_number": "12345", "email": "a@b.com", "password": "Password123"},
    )
    assert bad_mobile.status_code == 422

    # Invalid email
    bad_email = qa_client.post(
        "/api/auth/register",
        json={"full_name": "Valid User", "mobile_number": "9876543210", "email": "not-email", "password": "Password123"},
    )
    assert bad_email.status_code == 422

    # Short password & >72 byte password
    short_pw = qa_client.post(
        "/api/auth/register",
        json={"full_name": "Valid User", "mobile_number": "9876543210", "email": "a@b.com", "password": "short"},
    )
    assert short_pw.status_code == 422

    long_pw = qa_client.post(
        "/api/auth/register",
        json={"full_name": "Valid User", "mobile_number": "9876543210", "email": "a@b.com", "password": "x" * 73},
    )
    assert long_pw.status_code == 422

    # Missing required fields & wrong types
    missing = qa_client.post("/api/auth/register", json={"email": "a@b.com"})
    assert missing.status_code == 422

    wrong_type = qa_client.post(
        "/api/auth/register",
        json={"full_name": ["array"], "mobile_number": 9876543210, "email": "a@b.com", "password": "Password123"},
    )
    assert wrong_type.status_code == 422


def test_login_success_failures_and_token_validation(qa_client, qa_settings):
    register_user_and_headers(qa_client, email="loginuser@example.com", password="LoginPass@2026")

    ok = qa_client.post(
        "/api/auth/login",
        json={"email": "loginuser@example.com", "password": "LoginPass@2026"},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]

    # Wrong password & nonexistent user both return 401 with identical generic message
    wrong_pw = qa_client.post(
        "/api/auth/login",
        json={"email": "loginuser@example.com", "password": "WrongPassword!"},
    )
    unknown = qa_client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "LoginPass@2026"},
    )
    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json()["message"] == unknown.json()["message"]

    # /me with valid token succeeds & records login history
    me = qa_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert len(me.json()["login_history"]) == 1

    # Unauthorized / invalid / expired tokens rejected
    assert qa_client.get("/api/auth/me").status_code == 401
    assert qa_client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    expired_token = jwt.encode(
        {
            "sub": ok.json()["user"]["id"],
            "email": "loginuser@example.com",
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
            "type": "access",
        },
        qa_settings.JWT_SECRET_KEY,
        algorithm=qa_settings.JWT_ALGORITHM,
    )
    assert qa_client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401


def test_auth_handles_database_failure_cleanly(qa_settings, qa_repo, qa_rag):
    qa_repo.fail_operations = True
    with create_qa_client(qa_settings, qa_repo, qa_rag) as client:
        resp = client.post(
            "/api/auth/register",
            json={
                "full_name": "DB Failure Test",
                "mobile_number": "9876543210",
                "email": "dbfail@example.com",
                "password": "StrongPassword@1",
            },
        )
        assert resp.status_code == 502
        assert resp.json()["error"] == "EXTERNAL_SERVICE_ERROR"
