from unittest.mock import patch

from app.authority.schemas import IntegrationMethod, StatusSyncOutcome, SubmissionOutcome
from app.database.models import ComplaintStatus, LocationInfo
from tests.qa_helpers import make_image_bytes, register_user_and_headers


def _create_submitted_complaint(client, headers):
    loc = LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=10.0,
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
        "confidence": 0.94,
        "description": "Large pile of uncollected garbage.",
        "visual_evidence": ["Garbage heap on footpath"],
    }
    gen = {
        "issue_type": "garbage_dump",
        "issue_label": "Garbage Dump",
        "sector": "garbage",
        "sector_label": "Garbage & Solid Waste",
        "severity": "HIGH",
        "confidence": 0.94,
        "visual_evidence": ["Garbage heap on footpath"],
        "category_id": "3",
        "category_name": "Garbage Dump",
        "latitude": 16.501,
        "longitude": 80.672,
        "gps_accuracy": 10.0,
        "address": loc.formatted_address,
        "formal_description": "Large garbage dump along MG Road footpath.",
        "public_safety_impact": "Pest breeding and pedestrian obstruction.",
        "action_required": "Dispatch waste clearance truck immediately.",
        "suggested_landmark": "MG Road",
    }
    sub = SubmissionOutcome(
        success=True,
        status=ComplaintStatus.SUBMITTED,
        government_id="W03000C11122233",
        government_status="Open on Swachhata",
        submission_method=IntegrationMethod.OFFICIAL_API,
        portal_url="https://swachh.city/",
        message="Submitted",
        raw_summary={"generic_id": "W03000C11122233"},
    )
    with (
        patch("app.api.complaints.reverse_geocode", return_value=loc),
        patch("app.api.complaints.analyze_civic_issue", return_value=vis),
        patch("app.api.complaints.generate_formal_complaint", return_value=gen),
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/g.jpg"),
        patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint", return_value=sub),
    ):
        anl = client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("g.jpg", make_image_bytes(), "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        conf = client.post("/api/complaints/confirm", headers=headers, json={"analysis_id": anl.json()["analysis_id"]})
        assert conf.status_code == 201
        return conf.json()


def test_tracking_get_and_sync_lifecycle(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="track@example.com")
    other_headers, _ = register_user_and_headers(qa_client, email="othertrack@example.com")
    created = _create_submitted_complaint(qa_client, headers)
    cid = created["internal_complaint_id"]

    # Unauthorized & cross-user rejected
    assert qa_client.get(f"/api/tracking/{cid}").status_code == 401
    assert qa_client.get(f"/api/tracking/{cid}", headers=other_headers).status_code == 404
    assert qa_client.post(f"/api/tracking/{cid}/sync", headers=other_headers).status_code == 404
    assert qa_client.get("/api/tracking/OCR-UNKNOWN", headers=headers).status_code == 404

    get_resp = qa_client.get(f"/api/tracking/{cid}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["government_id"] == "W03000C11122233"
    assert get_resp.json()["supports_status_retrieval"] is True

    # Sync -> Assigned -> Resolved
    with patch(
        "app.authority.adapters.swachhata.adapter.SwachhataAdapter.fetch_status",
        return_value=StatusSyncOutcome(
            supported=True,
            status=ComplaintStatus.GOV_ASSIGNED,
            government_status="Assigned to Engineer",
            message="Synced live status: Assigned to Engineer.",
            details={"wardName": "Ward 4"},
        ),
    ):
        sync1 = qa_client.post(f"/api/tracking/{cid}/sync", headers=headers)
        assert sync1.status_code == 200
        assert sync1.json()["status"] == "Government Assigned"

    with patch(
        "app.authority.adapters.swachhata.adapter.SwachhataAdapter.fetch_status",
        return_value=StatusSyncOutcome(
            supported=True,
            status=ComplaintStatus.GOV_RESOLVED,
            government_status="Resolved on Swachhata",
            message="Synced live status: Resolved on Swachhata.",
        ),
    ):
        sync2 = qa_client.post(f"/api/tracking/{cid}/sync", headers=headers)
        assert sync2.status_code == 200
        assert sync2.json()["status"] == "Government Resolved"
