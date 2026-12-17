from unittest.mock import patch

from app.authority.schemas import IntegrationMethod, SubmissionOutcome
from app.database.models import ComplaintStatus, LocationInfo
from tests.qa_helpers import create_qa_client, make_image_bytes, register_user_and_headers


def test_multi_complaint_citizen_and_yes_no_confirmation_flow(qa_client, qa_repo):
    headers_a, user_a = register_user_and_headers(qa_client, email="citizena@example.com")
    headers_b, _ = register_user_and_headers(qa_client, email="citizenb@example.com")

    loc = LocationInfo(
        latitude=16.501066,
        longitude=80.672676,
        gps_accuracy=18.0,
        formatted_address="Benz Circle, Vijayawada, 520010, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )

    vision_manhole = {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "CRITICAL",
        "confidence": 0.97,
        "description": "Open manhole on street.",
        "visual_evidence": ["Open manhole pit"],
    }
    gen_manhole = {
        **vision_manhole,
        "category_id": "10",
        "category_name": "Open Manholes or Drains",
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "gps_accuracy": loc.gps_accuracy,
        "address": loc.formatted_address,
        "formal_description": "Open manhole near Benz Circle.",
        "public_safety_impact": "Immediate fall risk.",
        "action_required": "Cover manhole immediately.",
        "suggested_landmark": "Benz Circle",
    }

    vision_pothole = {
        "issue_type": "road_pothole_damage",
        "issue_label": "Potholes or Road Surface Damage",
        "sector": "roads",
        "sector_label": "Road Damage & Footpaths",
        "severity": "HIGH",
        "confidence": 0.91,
        "description": "Deep pothole on main lane.",
        "visual_evidence": ["Asphalt crater"],
    }
    gen_pothole = {
        **vision_pothole,
        "category_id": "AP_ENG_ROAD_01",
        "category_name": "Roads & Potholes Repair (Engineering Wing)",
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "gps_accuracy": loc.gps_accuracy,
        "address": loc.formatted_address,
        "formal_description": "Deep road pothole near Benz Circle.",
        "public_safety_impact": "Two-wheeler accident hazard.",
        "action_required": "Patch road surface.",
        "suggested_landmark": "Benz Circle Flyover",
    }

    with (
        patch("app.api.complaints.reverse_geocode", return_value=loc),
        patch("app.api.complaints.analyze_civic_issue", return_value=vision_manhole),
        patch("app.api.complaints.generate_formal_complaint", return_value=gen_manhole),
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/img1.jpg") as up_mock,
        patch(
            "app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint",
            return_value=SubmissionOutcome(
                success=True,
                status=ComplaintStatus.SUBMITTED,
                government_id="W03000C77711100",
                government_status="Open on Swachhata",
                submission_method=IntegrationMethod.OFFICIAL_API,
                portal_url="https://swachh.city/",
                message="Submitted",
                raw_summary={"generic_id": "W03000C77711100"},
            ),
        ) as sw_mock,
    ):
        # Citizen selects NO -> discard draft (0 uploads, 0 submissions)
        anl_no = qa_client.post(
            "/api/complaints/analyze",
            headers=headers_a,
            files={"image": ("no.jpg", make_image_bytes("JPEG", color=(10, 20, 30)), "image/jpeg")},
            data={"latitude": "16.501066", "longitude": "80.672676"},
        )
        assert anl_no.status_code == 200
        assert qa_client.delete(f"/api/complaints/drafts/{anl_no.json()['analysis_id']}", headers=headers_a).status_code == 200
        assert up_mock.call_count == 0
        assert sw_mock.call_count == 0

        # Citizen confirms YES for complaint 1 (Swachhata)
        anl1 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers_a,
            files={"image": ("yes1.jpg", make_image_bytes("JPEG", color=(15, 25, 35)), "image/jpeg")},
            data={"latitude": "16.501066", "longitude": "80.672676"},
        )
        c1 = qa_client.post("/api/complaints/confirm", headers=headers_a, json={"analysis_id": anl1.json()["analysis_id"]})
        assert c1.status_code == 201
        assert c1.json()["government_id"] == "W03000C77711100"

    # Second complaint by same citizen (Road pothole -> AP CDMA Portal Handoff)
    with (
        patch("app.api.complaints.reverse_geocode", return_value=loc),
        patch("app.api.complaints.analyze_civic_issue", return_value=vision_pothole),
        patch("app.api.complaints.generate_formal_complaint", return_value=gen_pothole),
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/img2.png"),
    ):
        anl2 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers_a,
            files={"image": ("yes2.png", make_image_bytes("PNG", color=(90, 40, 40)), "image/png")},
            data={"latitude": "16.501066", "longitude": "80.672676"},
        )
        assert anl2.status_code == 200
        assert anl2.json()["authority_id"] == "ap_cdma_puraseva"
        c2 = qa_client.post("/api/complaints/confirm", headers=headers_a, json={"analysis_id": anl2.json()["analysis_id"]})
        assert c2.status_code == 201
        assert c2.json()["status"] == "Awaiting Citizen Action"

    # Citizen A sees both complaints; Citizen B sees zero
    list_a = qa_client.get("/api/complaints", headers=headers_a).json()
    assert list_a["summary"]["total"] == 2
    assert list_a["summary"]["submitted"] == 1
    assert list_a["summary"]["awaiting_action"] == 1

    list_b = qa_client.get("/api/complaints", headers=headers_b).json()
    assert list_b["summary"]["total"] == 0
    assert len(qa_repo.complaints) == 2


def test_complaint_database_failure_returns_safe_502(qa_settings, qa_repo, qa_rag):
    with create_qa_client(qa_settings, qa_repo, qa_rag) as client:
        headers, _ = register_user_and_headers(client, email="dbdown@example.com")
        qa_repo.fail_operations = True
        resp = client.get("/api/complaints", headers=headers)
        assert resp.status_code == 401 or resp.status_code == 502  # get_current_user hits repo -> 502
        assert resp.status_code == 502
