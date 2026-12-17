def test_registration_end_to_end_flow(qa_client, qa_repo):
    # 1. Invalid inputs rejected before persistence
    bad = qa_client.post(
        "/api/auth/register",
        json={"full_name": "X", "mobile_number": "123", "email": "bad", "password": "123"},
    )
    assert bad.status_code == 422
    assert len(qa_repo.users) == 0

    # 2. Valid first-time registration persists user and returns valid JWT
    reg = qa_client.post(
        "/api/auth/register",
        json={
            "full_name": "Kiran Patel",
            "mobile_number": "+91 9876543210",
            "email": "Kiran.Patel@Example.COM",
            "password": "CitizenPassword@2026",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    uid = reg.json()["user"]["id"]

    # 3. Profile endpoint reflects saved normalized data
    me = qa_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["id"] == uid
    assert me.json()["user"]["email"] == "kiran.patel@example.com"
    assert me.json()["user"]["mobile_number"] == "9876543210"

    # 4. Duplicate registration rejected with 409
    dup = qa_client.post(
        "/api/auth/register",
        json={
            "full_name": "Kiran Patel",
            "mobile_number": "9876543210",
            "email": "kiran.patel@example.com",
            "password": "CitizenPassword@2026",
        },
    )
    assert dup.status_code == 409
    assert len(qa_repo.users) == 1
