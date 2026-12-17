from tests.qa_helpers import make_image_bytes, register_user_and_headers


def test_nosql_injection_and_type_confusion_rejected(qa_client):
    # Attempting MongoDB operator injection inside login/register payloads
    nosql_login = qa_client.post("/api/auth/login", json={"email": {"$ne": None}, "password": {"$gt": ""}})
    assert nosql_login.status_code == 422

    nosql_register = qa_client.post(
        "/api/auth/register",
        json={
            "full_name": "Hacker",
            "mobile_number": "9876543210",
            "email": {"$regex": ".*"},
            "password": "Password123!",
        },
    )
    assert nosql_register.status_code == 422


def test_spoofed_file_upload_and_path_traversal_safe(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="uploadsec@example.com")

    # HTML/JS payload disguised with .jpg extension & image/jpeg MIME header
    script_payload = b"<script>alert('xss')</script>" * 20
    resp = qa_client.post(
        "/api/complaints/analyze",
        headers=headers,
        files={"image": ("../../evil.jpg", script_payload, "image/jpeg")},
        data={"latitude": "16.501", "longitude": "80.672"},
    )
    assert resp.status_code == 422

    # Tiny / malformed binary disguised as PNG
    resp2 = qa_client.post(
        "/api/complaints/analyze",
        headers=headers,
        files={"image": ("tiny.png", make_image_bytes("PNG", size=(4, 4)), "image/png")},
        data={"latitude": "16.501", "longitude": "80.672"},
    )
    assert resp2.status_code == 422
