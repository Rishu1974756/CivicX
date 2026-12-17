import logging
from pathlib import Path
from unittest.mock import patch

from app.authority.schemas import IntegrationMethod, SubmissionOutcome
from app.core.exceptions import SecretRedactionFilter, redact_secrets
from app.database.models import ComplaintStatus, LocationInfo
from tests.qa_helpers import make_image_bytes, register_user_and_headers


def test_health_and_errors_never_leak_secrets(qa_client, qa_settings):
    health = qa_client.get("/health")
    assert health.status_code == 200
    body_text = health.text
    for secret in [
        qa_settings.GEMINI_API_KEY,
        qa_settings.GROQ_API_KEY,
        qa_settings.CLOUDINARY_API_SECRET,
        qa_settings.SWACHHATA_ACCESS_KEY,
        "QASecretPassword",
        qa_settings.JWT_SECRET_KEY,
    ]:
        assert secret not in body_text


def test_log_redaction_filter_masks_credentials():
    flt = SecretRedactionFilter()
    rec = logging.LogRecord(
        name="test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Failed request to http://api.swachh.city/sbm/v1/post-complaint?vendor_name=v&access_key=SECRET123&apiKey=KEY999",
        args=(),
        exc_info=None,
    )
    flt.filter(rec)
    assert "SECRET123" not in rec.msg
    assert "KEY999" not in rec.msg
    assert "QASecretPassword" not in redact_secrets("mongodb+srv://u:QASecretPassword@cluster.net/db")


def test_cross_user_isolation_and_duplicate_complaint_guard(qa_client):
    headers_a, _ = register_user_and_headers(qa_client, email="usera@example.com")
    headers_b, _ = register_user_and_headers(qa_client, email="userb@example.com")

    loc = LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=15.0,
        formatted_address="MG Road, Vijayawada, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )
    vis = {
        "issue_type": "garbage_dump",
        "issue_label": "Garbage Dump",
        "sector": "garbage",
        "sector_label": "Garbage & Solid Waste",
        "severity": "HIGH",
        "confidence": 0.9,
        "description": "Garbage dump.",
        "visual_evidence": ["Trash pile"],
    }
    gen = {
        **vis,
        "category_id": "3",
        "category_name": "Garbage Dump",
        "latitude": 16.501,
        "longitude": 80.672,
        "gps_accuracy": 15.0,
        "address": loc.formatted_address,
        "formal_description": "Garbage dump.",
        "public_safety_impact": "Sanitation hazard.",
        "action_required": "Remove garbage.",
        "suggested_landmark": "MG Road",
    }
    same_img = make_image_bytes("JPEG", color=(12, 34, 56))

    with (
        patch("app.api.complaints.reverse_geocode", return_value=loc),
        patch("app.api.complaints.analyze_civic_issue", return_value=vis),
        patch("app.api.complaints.generate_formal_complaint", return_value=gen),
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/same.jpg"),
        patch(
            "app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint",
            return_value=SubmissionOutcome(
                success=True,
                status=ComplaintStatus.SUBMITTED,
                government_id="W03000C888",
                government_status="Open on Swachhata",
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url="https://swachh.city/",
                message="Submitted",
            ),
        ),
    ):
        a1 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers_a,
            files={"image": ("same.jpg", same_img, "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        aid1 = a1.json()["analysis_id"]
        c1 = qa_client.post("/api/complaints/confirm", headers=headers_a, json={"analysis_id": aid1})
        assert c1.status_code == 201
        cid = c1.json()["internal_complaint_id"]

        # Cross-user access blocked across detail, tracking, sync, confirm
        assert qa_client.get(f"/api/complaints/{cid}", headers=headers_b).status_code == 404
        assert qa_client.get(f"/api/tracking/{cid}", headers=headers_b).status_code == 404
        assert qa_client.post(f"/api/tracking/{cid}/sync", headers=headers_b).status_code == 404
        assert qa_client.post("/api/complaints/confirm", headers=headers_b, json={"analysis_id": aid1}).status_code == 404

        # Duplicate image submission for same authority blocked with 409
        a2 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers_a,
            files={"image": ("same.jpg", same_img, "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        dup_conf = qa_client.post(
            "/api/complaints/confirm",
            headers=headers_a,
            json={"analysis_id": a2.json()["analysis_id"]},
        )
        assert dup_conf.status_code == 409


def test_frontend_bundle_contains_no_backend_secrets():
    frontend_src = Path("frontend/src")
    forbidden_tokens = [
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "MONGODB_URI",
        "CLOUDINARY_API_SECRET",
        "SWACHHATA_ACCESS_KEY",
    ]
    for ts_file in frontend_src.rglob("*"):
        if ts_file.is_file() and ts_file.suffix in {".ts", ".tsx"}:
            content = ts_file.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                assert token not in content, f"Secret env ref {token} found in {ts_file}"
