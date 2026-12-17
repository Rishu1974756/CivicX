from tests.qa_helpers import register_user_and_headers


def test_login_logout_and_protected_access_flow(qa_client):
    register_user_and_headers(
        qa_client,
        email="sita@example.com",
        mobile="9876501234",
        full_name="Sita Devi",
        password="SitaPassword@2026",
    )

    # 1. Invalid password rejected without recording login history
    bad_login = qa_client.post("/api/auth/login", json={"email": "sita@example.com", "password": "WrongPassword!"})
    assert bad_login.status_code == 401

    # 2. Valid login succeeds and records login event
    ok_login = qa_client.post("/api/auth/login", json={"email": "sita@example.com", "password": "SitaPassword@2026"})
    assert ok_login.status_code == 200
    headers = {"Authorization": f"Bearer {ok_login.json()['access_token']}"}

    me = qa_client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert len(me.json()["login_history"]) == 1

    # 3. Profile update persists
    upd = qa_client.put(
        "/api/auth/profile",
        headers=headers,
        json={"full_name": "Sita Updated", "mobile_number": "9123456780"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Sita Updated"

    # 4. Simulated logout (no token sent) blocks all protected endpoints
    for method, url in [
        ("GET", "/api/auth/me"),
        ("PUT", "/api/auth/profile"),
        ("GET", "/api/complaints"),
        ("POST", "/api/complaints/confirm"),
        ("GET", "/api/tracking/OCR-1"),
    ]:
        resp = qa_client.request(method, url)
        assert resp.status_code == 401
