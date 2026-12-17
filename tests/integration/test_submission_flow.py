from unittest.mock import patch

from app.authority.schemas import IntegrationMethod, SubmissionOutcome
from app.core.exceptions import ExternalServiceError
from app.database.models import ComplaintStatus, LocationInfo
from tests.qa_helpers import create_qa_client, make_image_bytes, register_user_and_headers


def _prepare_swachhata_draft(client, headers):
    loc = LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=10.0,
        formatted_address="MG Road, Vijayawada, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )
    vis = {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "HIGH",
        "confidence": 0.92,
        "description": "Open drain.",
        "visual_evidence": ["Open drain"],
    }
    gen = {
        **vis,
        "category_id": "10",
        "category_name": "Open Manholes or Drains",
        "latitude": 16.501,
        "longitude": 80.672,
        "gps_accuracy": 10.0,
        "address": loc.formatted_address,
        "formal_description": "Open drain on MG Road.",
        "public_safety_impact": "Hazard.",
        "action_required": "Cover drain.",
        "suggested_landmark": "MG Road",
    }
    with (
        patch("app.api.complaints.reverse_geocode", return_value=loc),
        patch("app.api.complaints.analyze_civic_issue", return_value=vis),
        patch("app.api.complaints.generate_formal_complaint", return_value=gen),
    ):
        resp = client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("d.jpg", make_image_bytes(), "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        assert resp.status_code == 200
        return resp.json()["analysis_id"]


def test_submission_cloudinary_failure_blocks_swachhata_and_records_failed(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="subfail@example.com")
    aid = _prepare_swachhata_draft(qa_client, headers)

    with (
        patch("app.api.complaints.upload_complaint_image", side_effect=ExternalServiceError("Cloudinary timeout")),
        patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint") as mock_sw,
    ):
        resp = qa_client.post("/api/complaints/confirm", headers=headers, json={"analysis_id": aid})
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "Submission Failed"
        assert data["government_id"] is None
        assert data["image_evidence_status"] == "UPLOAD_FAILED"
        assert mock_sw.call_count == 0


def test_submission_swachhata_failure_preserves_image_url_and_marks_failed(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="swfail@example.com")
    aid = _prepare_swachhata_draft(qa_client, headers)

    fail_outcome = SubmissionOutcome(
        success=False,
        status=ComplaintStatus.SUBMISSION_FAILED,
        submission_method=IntegrationMethod.OFFICIAL_API,
        portal_url="https://swachh.city/",
        message="Swachhata API timed out.",
        raw_summary={"error": "TIMEOUT"},
    )
    with (
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/img.jpg"),
        patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint", return_value=fail_outcome),
    ):
        resp = qa_client.post("/api/complaints/confirm", headers=headers, json={"analysis_id": aid})
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "Submission Failed"
        assert data["image_url"] == "https://res.cloudinary.com/qa/img.jpg"


def test_submission_unconfigured_cloudinary_still_allows_portal_handoff(qa_settings, qa_repo, qa_rag):
    no_cloud = qa_settings.model_copy(
        update={"CLOUDINARY_CLOUD_NAME": "", "CLOUDINARY_API_KEY": "", "CLOUDINARY_API_SECRET": ""}
    )
    with create_qa_client(no_cloud, qa_repo, qa_rag) as client:
        headers, _ = register_user_and_headers(client, email="handoff@example.com")
        aid = _prepare_swachhata_draft(client, headers)

        # Switch to AP CDMA portal handoff and confirm without Cloudinary
        reselect_gen = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "HIGH",
            "confidence": 0.92,
            "visual_evidence": ["Open drain"],
            "category_id": "AP_SAN_DRAIN_01",
            "category_name": "Open Manhole / Storm Water Drain",
            "latitude": 16.501,
            "longitude": 80.672,
            "gps_accuracy": 10.0,
            "address": "MG Road, Vijayawada, Andhra Pradesh",
            "formal_description": "Open drain on MG Road.",
            "public_safety_impact": "Hazard.",
            "action_required": "Cover drain.",
            "suggested_landmark": "MG Road",
        }
        with patch("app.api.complaints.generate_formal_complaint", return_value=reselect_gen):
            reselect = client.post(
                f"/api/complaints/drafts/{aid}/reselect-authority",
                headers=headers,
                json={"authority_id": "ap_cdma_puraseva"},
            )
            assert reselect.status_code == 200

        conf = client.post("/api/complaints/confirm", headers=headers, json={"analysis_id": aid})
        assert conf.status_code == 201
        data = conf.json()
        assert data["status"] == "Awaiting Citizen Action"
        assert data["authority_portal_url"] == "https://cdma.ap.gov.in/"
        assert data["image_evidence_status"] == "CLOUDINARY_NOT_CONFIGURED"
