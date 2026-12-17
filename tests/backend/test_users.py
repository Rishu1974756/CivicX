from tests.qa_helpers import create_qa_client, register_user_and_headers


def test_user_profile_read_and_update(qa_client):
    headers, user = register_user_and_headers(qa_client, email="profile@example.com", mobile="9876543210")

    me = qa_client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["id"] == user["id"]
    assert me.json()["user"]["email"] == "profile@example.com"

    updated = qa_client.put(
        "/api/auth/profile",
        headers=headers,
        json={"full_name": "Updated Citizen Name", "mobile_number": "9123456789"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Updated Citizen Name"
    assert updated.json()["mobile_number"] == "9123456789"
    assert "password_hash" not in updated.json()


def test_user_profile_validation_and_unauthorized(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="val@example.com")

    # Unauthorized
    unauth = qa_client.put("/api/auth/profile", json={"full_name": "Test", "mobile_number": "9876543210"})
    assert unauth.status_code == 401

    # Whitespace name rejected
    bad_name = qa_client.put("/api/auth/profile", headers=headers, json={"full_name": "   ", "mobile_number": "9876543210"})
    assert bad_name.status_code == 422

    # Invalid mobile rejected
    bad_mobile = qa_client.put("/api/auth/profile", headers=headers, json={"full_name": "Good Name", "mobile_number": "123"})
    assert bad_mobile.status_code == 422

    # Missing fields rejected
    missing = qa_client.put("/api/auth/profile", headers=headers, json={"full_name": "Only Name"})
    assert missing.status_code == 422


def test_user_profile_deleted_or_db_error(qa_settings, qa_repo, qa_rag):
    with create_qa_client(qa_settings, qa_repo, qa_rag) as client:
        headers, user = register_user_and_headers(client, email="ghost@example.com")
        qa_repo.users.pop(user["id"], None)
        missing_resp = client.get("/api/auth/me", headers=headers)
        assert missing_resp.status_code == 401

        qa_repo.fail_operations = True
        db_err = client.get("/api/auth/me", headers=headers)
        assert db_err.status_code == 502
