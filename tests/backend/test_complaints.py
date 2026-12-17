from unittest.mock import patch

from app.authority.schemas import IntegrationMethod, SubmissionOutcome
from app.core.exceptions import ExternalServiceError
from app.database.models import ComplaintStatus, LocationInfo
from tests.qa_helpers import make_image_bytes, register_user_and_headers


def _mock_location():
    return LocationInfo(
        latitude=16.501066,
        longitude=80.672676,
        gps_accuracy=12.0,
        formatted_address="MG Road, Vijayawada, 520010, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
        postcode="520010",
    )


def _mock_vision():
    return {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "CRITICAL",
        "confidence": 0.96,
        "description": "Open manhole with displaced metal cover.",
        "visual_evidence": ["Open pit", "Displaced metal cover"],
    }


def _mock_generated(category_id="10", category_name="Open Manholes or Drains"):
    loc = _mock_location()
    return {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "CRITICAL",
        "confidence": 0.96,
        "visual_evidence": ["Open pit", "Displaced metal cover"],
        "category_id": category_id,
        "category_name": category_name,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "gps_accuracy": loc.gps_accuracy,
        "address": loc.formatted_address,
        "formal_description": "Open manhole on MG Road poses immediate fall danger.",
        "public_safety_impact": "High risk of serious pedestrian and vehicle injury.",
        "action_required": "Place hazard cones and reinstall manhole cover.",
        "suggested_landmark": "MG Road Junction",
    }


def test_complaints_empty_list_and_unauthorized(qa_client):
    assert qa_client.get("/api/complaints").status_code == 401
    assert qa_client.post("/api/complaints/confirm", json={"analysis_id": "ANL-1"}).status_code == 401

    headers, _ = register_user_and_headers(qa_client, email="empty@example.com")
    empty = qa_client.get("/api/complaints", headers=headers)
    assert empty.status_code == 200
    assert empty.json()["complaints"] == []
    assert empty.json()["summary"]["total"] == 0


def test_analyze_invalid_inputs_and_timeouts(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="badin@example.com")

    # Missing image
    assert (
        qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            data={"latitude": "16.5", "longitude": "80.6"},
        ).status_code
        == 422
    )

    # Corrupt / non-image bytes
    assert (
        qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("test.jpg", b"not-a-valid-image", "image/jpeg")},
            data={"latitude": "16.5", "longitude": "80.6"},
        ).status_code
        == 422
    )

    # Invalid coordinates (0, 0) & string type mismatch
    assert (
        qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("ok.jpg", make_image_bytes(), "image/jpeg")},
            data={"latitude": "0.0", "longitude": "0.0"},
        ).status_code
        == 422
    )
    assert (
        qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("ok.jpg", make_image_bytes(), "image/jpeg")},
            data={"latitude": "not-a-float", "longitude": "80.6"},
        ).status_code
        == 422
    )

    # External timeout during reverse geocoding returns 502 cleanly
    with patch("app.api.complaints.reverse_geocode", side_effect=ExternalServiceError("Nominatim timeout", status_code=504)):
        timeout_resp = qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("ok.jpg", make_image_bytes(), "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        assert timeout_resp.status_code == 504


def test_draft_discard_reselect_and_confirm_validation(qa_client):
    headers, _ = register_user_and_headers(qa_client, email="flow@example.com")
    other_headers, _ = register_user_and_headers(qa_client, email="otherflow@example.com")

    with (
        patch("app.api.complaints.reverse_geocode", return_value=_mock_location()),
        patch("app.api.complaints.analyze_civic_issue", return_value=_mock_vision()),
        patch("app.api.complaints.generate_formal_complaint", return_value=_mock_generated()),
    ):
        anl1 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("m1.png", make_image_bytes("PNG"), "image/png")},
            data={"latitude": "16.501066", "longitude": "80.672676"},
        )
        assert anl1.status_code == 200
        aid1 = anl1.json()["analysis_id"]

        # Reselect invalid authority -> 404
        bad_res = qa_client.post(
            f"/api/complaints/drafts/{aid1}/reselect-authority",
            headers=headers,
            json={"authority_id": "nonexistent_authority"},
        )
        assert bad_res.status_code == 404

        # Another user cannot reselect this draft -> 404
        cross_res = qa_client.post(
            f"/api/complaints/drafts/{aid1}/reselect-authority",
            headers=other_headers,
            json={"authority_id": "ap_cdma_puraseva"},
        )
        assert cross_res.status_code == 404

        # Citizen selects NO -> discard deletes draft so confirm afterward fails 404
        disc = qa_client.delete(f"/api/complaints/drafts/{aid1}", headers=headers)
        assert disc.status_code == 200
        assert disc.json()["discarded"] is True

        confirm_after_discard = qa_client.post(
            "/api/complaints/confirm",
            headers=headers,
            json={"analysis_id": aid1},
        )
        assert confirm_after_discard.status_code == 404

        # Oversized override rejected by Pydantic max_length
        too_long = qa_client.post(
            "/api/complaints/confirm",
            headers=headers,
            json={"analysis_id": "ANL-ANY", "formal_description_override": "x" * 4001},
        )
        assert too_long.status_code == 422

        # Fresh analysis -> Confirm YES with overrides -> verified stored
        anl2 = qa_client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("m2.jpg", make_image_bytes("JPEG"), "image/jpeg")},
            data={"latitude": "16.501066", "longitude": "80.672676", "gps_accuracy": "12.0"},
        )
        aid2 = anl2.json()["analysis_id"]

        mock_out = SubmissionOutcome(
            success=True,
            status=ComplaintStatus.SUBMITTED,
            government_id="W03000C99988877",
            government_status="Open on Swachhata",
            submission_method=IntegrationMethod.OFFICIAL_API,
            portal_url="https://swachh.city/",
            message="Complaint submitted to Swachhata successfully.",
            raw_summary={"generic_id": "W03000C99988877"},
        )
        with (
            patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/qa/m2.jpg"),
            patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint", return_value=mock_out),
        ):
            conf = qa_client.post(
                "/api/complaints/confirm",
                headers=headers,
                json={
                    "analysis_id": aid2,
                    "landmark_override": "Opposite City Hospital",
                    "formal_description_override": "Verified open manhole near City Hospital entrance.",
                    "idempotency_key": "idem-m2",
                },
            )
            assert conf.status_code == 201
            created = conf.json()
            assert created["landmark"] == "Opposite City Hospital"
            assert created["formal_description"] == "Verified open manhole near City Hospital entrance."
            assert created["government_id"] == "W03000C99988877"
            assert created["image_url"] == "https://res.cloudinary.com/qa/m2.jpg"
            assert qa_client.get(f"/api/complaints/{created['internal_complaint_id']}", headers=other_headers).status_code == 404
