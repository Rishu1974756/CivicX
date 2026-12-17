from pathlib import Path
from unittest.mock import patch

from app.authority.registry import build_default_registry
from tests.qa_helpers import make_image_bytes, register_user_and_headers


def _road_vision(*args, **kwargs):
    return {
        "is_civic_issue": True,
        "sector": "roads",
        "sector_label": "Road Damage & Footpaths",
        "issue_type": "road_pothole_damage",
        "issue_label": "Potholes or Road Surface Damage",
        "severity": "HIGH",
        "confidence": 0.92,
        "visual_evidence": ["Deep asphalt pothole"],
        "description": "Large pothole on carriageway.",
        "safety_concern": "Vehicle swerve risk",
        "needs_more_info": False,
        "additional_info_prompt": None,
    }


def _fake_draft(*args, **kwargs):
    vd = kwargs["vision_data"]
    loc = kwargs["location"]
    return {
        "issue_type": vd["issue_type"],
        "issue_label": vd["issue_label"],
        "sector": vd["sector"],
        "sector_label": vd["sector_label"],
        "severity": vd["severity"],
        "confidence": vd["confidence"],
        "visual_evidence": vd["visual_evidence"],
        "category_id": str(kwargs["category_id"]),
        "category_name": str(kwargs["category_name"]),
        "latitude": float(loc.latitude),
        "longitude": float(loc.longitude),
        "gps_accuracy": loc.gps_accuracy,
        "address": loc.formatted_address,
        "subject": "Road Pothole Repair Needed",
        "language": kwargs.get("language", "en"),
        "formal_description": "Deep pothole observed at location requiring patching.",
        "public_safety_impact": "Damage to vehicles and two-wheeler skidding risk.",
        "action_required": "Repair road surface and barricade cavity.",
        "suggested_landmark": "Near Highway Junction",
        "token_usage": {"total_tokens": 110},
    }


def _fake_loc(*args, **kwargs):
    from app.database.models import LocationInfo

    return LocationInfo(
        latitude=16.5062,
        longitude=80.6480,
        gps_accuracy=10.0,
        formatted_address="Benz Circle, Vijayawada, Andhra Pradesh",
        city="Vijayawada",
        district="NTR",
        state="Andhra Pradesh",
        state_id="ap",
        osm_url="https://www.openstreetmap.org/?mlat=16.506200&mlon=80.648000#map=18/16.506200/80.648000",
        google_maps_url="https://www.google.com/maps?q=16.506200,80.648000",
    )


def test_road_ambiguity_category_correction_nearby_duplicate_and_resolution_verification(qa_client, qa_settings):
    headers1, _ = register_user_and_headers(qa_client, email="cit1@example.com", mobile="9876543211")
    headers2, _ = register_user_and_headers(qa_client, email="cit2@example.com", mobile="9876543212")

    with (
        patch("app.api.complaints.reverse_geocode", side_effect=_fake_loc),
        patch("app.api.complaints.analyze_civic_issue", side_effect=_road_vision),
        patch("app.api.complaints.generate_formal_complaint", side_effect=_fake_draft),
        patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/demo/image/upload/v1/road.jpg"),
    ):
        # 1. Road damage without road_ownership flags ambiguity
        r1 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers1,
            files={"image": ("road.jpg", make_image_bytes("JPEG"), "image/jpeg")},
            data={"latitude": "16.5062", "longitude": "80.6480"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["ambiguity_info"]["is_ambiguous"] is True
        assert any(q["field"] == "road_ownership" for q in d1["ambiguity_info"]["clarification_questions"])

        # 2. Reselecting with road_ownership=national_highway resolves cleanly to NHAI
        r_nhai = qa_client.post(
            f"/api/complaints/drafts/{d1['analysis_id']}/reselect-authority",
            headers=headers1,
            json={"authority_id": "nhai_highways", "road_ownership": "national_highway"},
        )
        assert r_nhai.status_code == 200, r_nhai.text
        assert r_nhai.json()["authority_id"] == "nhai_highways"
        assert r_nhai.json()["ambiguity_info"]["is_ambiguous"] is False

        # 3. Citizen corrects mistaken AI category -> re-routes and bumps version
        r_cat = qa_client.post(
            f"/api/complaints/drafts/{d1['analysis_id']}/change-category",
            headers=headers1,
            json={"issue_type": "broken_streetlight"},
        )
        assert r_cat.status_code == 200, r_cat.text
        assert r_cat.json()["issue_type"] == "broken_streetlight"
        assert r_cat.json()["citizen_corrected_category"] is True

        # Switch back to road pothole & confirm submission (in demo mode via simulated local log)
        qa_client.post(
            f"/api/complaints/drafts/{d1['analysis_id']}/change-category",
            headers=headers1,
            json={"issue_type": "road_pothole_damage"},
        )
        c1 = qa_client.post(
            "/api/complaints/confirm",
            headers=headers1,
            json={"analysis_id": d1["analysis_id"], "confirmed": True},
        )
        assert c1.status_code == 201, c1.text
        comp = c1.json()
        cid = comp["internal_complaint_id"]
        assert comp["app_mode"] == "demo"

        # 4. Nearby similar complaint triggers privacy-preserving duplicate warning for 2nd citizen (without exposing cit1 PII!)
        r2 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers2,
            files={"image": ("road2.png", make_image_bytes("PNG", color=(10, 80, 120)), "image/png")},
            data={"latitude": "16.5063", "longitude": "80.6481"},
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["duplicate_warning"] is not None
        assert d2["duplicate_warning"]["has_similar_nearby"] is True
        assert "cit1@example.com" not in str(d2["duplicate_warning"])
        assert "9876543211" not in str(d2["duplicate_warning"])

        # 5. Citizen simulates Demo Authority Reply through LangGraph -> Disputes Resolution -> Preserves Official Status!
    with patch("app.agents.gmail_tracking_agent.analyze_email_with_groq") as mock_analyze:
        from app.agents.gmail_tracking_agent import EmailAnalysisResult

        mock_analyze.return_value = EmailAnalysisResult(
            civicx_reference=comp["reference_number"],
            official_complaint_id="DEMO-AP-889",
            email_type="authority_reported_resolution",
            proposed_status="authority_reports_resolution",
            summary="Simulated municipal desk marked issue resolved.",
            evidence_quotes=["has been resolved"],
            requires_manual_review=False,
        )
        sim_ok = qa_client.post(
            f"/api/complaints/demo/simulate-reply/{cid}",
            headers=headers1,
            json={"stage": "resolution"},
        )
        assert sim_ok.status_code == 200, sim_ok.text
        assert sim_ok.json()["complaint"]["status"] == "Government Resolved"

    # Citizen disputes resolution -> official status preserved, citizen verdict recorded!
    dispute = qa_client.post(
        f"/api/complaints/{cid}/resolution-feedback",
        headers=headers1,
        json={"resolution_status": "still_unresolved", "comments": "Pothole is still open."},
    )
    assert dispute.status_code == 200, dispute.text
    d_body = dispute.json()
    assert d_body["status"] == "Government Resolved"
    assert d_body["internal_status"] == "citizen_disputed_resolution"
    assert d_body["resolution_feedback"]["status"] == "still_unresolved"


def test_registry_covers_all_28_states_and_8_uts(qa_client):
    resp = qa_client.get("/api/authorities/registry")
    assert resp.status_code == 200, resp.text
    summary = resp.json()["registry"]["coverage_summary"]
    assert summary["states_covered"] == 28
    assert summary["union_territories_covered"] == 8

    reg = build_default_registry()
    reg_ids = {a.metadata.authority_id for a in reg.list_adapters()}
    assert "nhai_highways" in reg_ids
    assert "karnataka_janaspandana" in reg_ids
    assert Path("government_api_registry/registry.json").exists()
