import jwt

from app.core.security import hash_password, verify_password
from tests.qa_helpers import register_user_and_headers


def test_bcrypt_unique_salts_and_no_password_hash_exposure(qa_client):
    h1 = hash_password("SamePassword@123")
    h2 = hash_password("SamePassword@123")
    assert h1 != h2
    assert verify_password("SamePassword@123", h1) is True
    assert verify_password("SamePassword@123", h2) is True

    headers, reg_user = register_user_and_headers(qa_client, email="sec@example.com")
    assert "password_hash" not in reg_user

    login = qa_client.post(
        "/api/auth/login",
        json={"email": "sec@example.com", "password": "CitizenPass@2026"},
    ).json()
    assert "password_hash" not in login["user"]

    me = qa_client.get("/api/auth/me", headers=headers).json()
    assert "password_hash" not in me["user"]


def test_jwt_tampering_alg_none_and_missing_bearer_rejected(qa_client, qa_settings):
    headers, user = register_user_and_headers(qa_client, email="jwt@example.com")
    token = headers["Authorization"].split(" ", 1)[1]

    # Signed with wrong secret
    forged = jwt.encode({"sub": user["id"], "type": "access", "iat": 1, "exp": 9999999999}, "wrong-secret-key-at-least-32-chars!", algorithm="HS256")
    assert qa_client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401

    # Unsigned alg=none token
    header_b64 = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0"
    payload_b64 = token.split(".")[1]
    assert qa_client.get("/api/auth/me", headers={"Authorization": f"Bearer {header_b64}.{payload_b64}."}).status_code == 401

    # Wrong scheme
    assert qa_client.get("/api/auth/me", headers={"Authorization": f"Basic {token}"}).status_code == 401
