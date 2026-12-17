from unittest.mock import patch

import chromadb
from fastapi.testclient import TestClient

from app.authority.schemas import IntegrationMethod, StatusSyncOutcome, SubmissionOutcome
from app.database.models import ComplaintStatus, LocationInfo
from app.main import create_app
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from backend_helpers import DeterministicTestEmbeddings, make_test_image_bytes


def _build_test_client(test_settings, fake_repo):
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=test_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicTestEmbeddings(),
        collection_name="integration_test_docs",
        client=chroma_client,
    )
    seed_knowledge_base(kb, test_settings)
    retriever = AuthorityRagRetriever(settings=test_settings, knowledge_base=kb, auto_seed=False)
    app = create_app(
        settings_override=test_settings,
        repo_override=fake_repo,
        rag_retriever_override=retriever,
    )
    return TestClient(app)


def _register_and_auth_headers(client: TestClient, email: str = "citizen@example.com"):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rishu Citizen",
            "mobile_number": "+91 9876543210",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_and_profile_endpoints(test_settings, fake_repo):
    with _build_test_client(test_settings, fake_repo) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["authorities_loaded"] >= 3

        headers = _register_and_auth_headers(client)

        # Duplicate registration blocked
        dup = client.post(
            "/api/auth/register",
            json={
                "full_name": "Rishu Citizen",
                "mobile_number": "9876543210",
                "email": "citizen@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert dup.status_code == 409

        # Wrong password and unknown email give generic 401
        bad_pw = client.post("/api/auth/login", json={"email": "citizen@example.com", "password": "WrongPassword1!"})
        bad_email = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1!"})
        assert bad_pw.status_code == 401
        assert bad_email.status_code == 401
        assert bad_pw.json()["message"] == bad_email.json()["message"]

        # Valid login records login history
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen@example.com", "password": "StrongPassword123!"},
        )
        assert login_resp.status_code == 200
        assert "password_hash" not in login_resp.json()["user"]

        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert len(me.json()["login_history"]) == 1

        prof = client.put(
            "/api/auth/profile",
            headers=headers,
            json={"full_name": "Rishu Updated", "mobile_number": "9123456789"},
        )
        assert prof.status_code == 200
        assert prof.json()["full_name"] == "Rishu Updated"
        assert prof.json()["mobile_number"] == "9123456789"


def test_full_citizen_complaint_workflow_with_mocks(test_settings, fake_repo):
    with _build_test_client(test_settings, fake_repo) as client:
        headers = _register_and_auth_headers(client)
        other_headers = _register_and_auth_headers(client, email="other@example.com")

        mock_location = LocationInfo(
            latitude=16.501066,
            longitude=80.672676,
            gps_accuracy=15.0,
            formatted_address="Gurunanak Colony, Vijayawada, 520001, Andhra Pradesh",
            city="Vijayawada",
            state="Andhra Pradesh",
            postcode="520001",
        )
        mock_vision = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "CRITICAL",
            "confidence": 0.98,
            "description": "Open manhole with displaced iron cover on public road.",
            "visual_evidence": ["Open manhole pit", "Displaced cover"],
        }
        mock_generated = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "CRITICAL",
            "confidence": 0.98,
            "visual_evidence": ["Open manhole pit", "Displaced cover"],
            "category_id": "10",
            "category_name": "Open Manholes or Drains",
            "latitude": 16.501066,
            "longitude": 80.672676,
            "gps_accuracy": 15.0,
            "address": mock_location.formatted_address,
            "formal_description": "An open manhole with displaced cover presents a grave public hazard.",
            "public_safety_impact": "Severe risk of fall injury to pedestrians and motorists.",
            "action_required": "Immediately barricade the opening and reinstall the cover.",
            "suggested_landmark": "Gurunanak Colony Main Road",
        }
        mock_submit_outcome = SubmissionOutcome(
            success=True,
            status=ComplaintStatus.SUBMITTED,
            government_id="W03000C28597596",
            government_status="Open on Swachhata",
            submission_method=IntegrationMethod.OFFICIAL_API,
            portal_url="https://swachh.city/",
            message="Complaint submitted to Swachhata successfully.",
            raw_summary={"generic_id": "W03000C28597596"},
        )
        mock_sync_outcome = StatusSyncOutcome(
            supported=True,
            status=ComplaintStatus.GOV_RESOLVED,
            government_status="Resolved on Swachhata",
            message="Synced live status from Swachhata: Resolved on Swachhata.",
            details={"wardName": "Patamata Ward 7"},
        )

        img_bytes = make_test_image_bytes("JPEG")

        with (
            patch("app.api.complaints.reverse_geocode", return_value=mock_location),
            patch("app.api.complaints.analyze_civic_issue", return_value=mock_vision),
            patch("app.api.complaints.generate_formal_complaint", return_value=mock_generated),
            patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/demo/manhole.jpg") as mock_upload,
            patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint", return_value=mock_submit_outcome) as mock_submit,
            patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.fetch_status", return_value=mock_sync_outcome),
        ):
            # Step 1: Analyze only (no Cloudinary upload or Swachhata call yet!)
            analyze_resp = client.post(
                "/api/complaints/analyze",
                headers=headers,
                files={"image": ("manhole.jpg", img_bytes, "image/jpeg")},
                data={"latitude": "16.501066", "longitude": "80.672676", "gps_accuracy": "15.0"},
            )
            assert analyze_resp.status_code == 200
            draft = analyze_resp.json()
            assert draft["authority_id"] == "swachhata_mohua"
            assert draft["category_id"] == "10"
            assert draft["rag_status"] == "retrieved"
            assert len(draft["rag_sources"]) > 0
            assert mock_upload.call_count == 0
            assert mock_submit.call_count == 0

            # Step 2: Confirm & Submit
            confirm_resp = client.post(
                "/api/complaints/confirm",
                headers=headers,
                json={"analysis_id": draft["analysis_id"], "idempotency_key": "idem-001"},
            )
            assert confirm_resp.status_code == 201
            created = confirm_resp.json()
            assert created["government_id"] == "W03000C28597596"
            assert created["status"] == "Submitted"
            assert created["image_url"] == "https://res.cloudinary.com/demo/manhole.jpg"
            assert mock_upload.call_count == 1
            assert mock_submit.call_count == 1

            # Duplicate confirmation blocked (409)
            dup_resp = client.post(
                "/api/complaints/confirm",
                headers=headers,
                json={"analysis_id": draft["analysis_id"], "idempotency_key": "idem-001"},
            )
            assert dup_resp.status_code == 409

            # Cross-user access denied (404)
            other_detail = client.get(f"/api/complaints/{created['internal_complaint_id']}", headers=other_headers)
            assert other_detail.status_code == 404

            # My complaints list
            list_resp = client.get("/api/complaints", headers=headers)
            assert list_resp.status_code == 200
            assert list_resp.json()["summary"]["submitted"] == 1

            # Status sync
            sync_resp = client.post(f"/api/tracking/{created['internal_complaint_id']}/sync", headers=headers)
            assert sync_resp.status_code == 200
            assert sync_resp.json()["status"] == "Government Resolved"


def test_portal_handoff_and_reselection_workflow(test_settings, fake_repo):
    with _build_test_client(test_settings, fake_repo) as client:
        headers = _register_and_auth_headers(client)

        mock_location = LocationInfo(
            latitude=16.501,
            longitude=80.672,
            gps_accuracy=20.0,
            formatted_address="Patamata, Vijayawada, Andhra Pradesh",
            city="Vijayawada",
            state="Andhra Pradesh",
        )
        mock_vision = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "HIGH",
            "confidence": 0.9,
            "description": "Open drain without slab.",
            "visual_evidence": ["Open drain"],
        }
        mock_generated = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "HIGH",
            "confidence": 0.9,
            "visual_evidence": ["Open drain"],
            "category_id": "AP_SAN_DRAIN_01",
            "category_name": "Open Manhole / Storm Water Drain",
            "latitude": 16.501,
            "longitude": 80.672,
            "gps_accuracy": 20.0,
            "address": mock_location.formatted_address,
            "formal_description": "Open storm water drain hazard.",
            "public_safety_impact": "Vehicle and pedestrian hazard.",
            "action_required": "Cover drain immediately.",
            "suggested_landmark": "Patamata Road",
        }

        with (
            patch("app.api.complaints.reverse_geocode", return_value=mock_location),
            patch("app.api.complaints.analyze_civic_issue", return_value=mock_vision),
            patch("app.api.complaints.generate_formal_complaint", return_value=mock_generated),
            patch("app.api.complaints.upload_complaint_image", return_value="https://res.cloudinary.com/demo/drain.png"),
        ):
            analyze = client.post(
                "/api/complaints/analyze",
                headers=headers,
                files={"image": ("drain.png", make_test_image_bytes("PNG"), "image/png")},
                data={"latitude": "16.501", "longitude": "80.672"},
            )
            assert analyze.status_code == 200
            aid = analyze.json()["analysis_id"]

            reselect = client.post(
                f"/api/complaints/drafts/{aid}/reselect-authority",
                headers=headers,
                json={"authority_id": "ap_cdma_puraseva"},
            )
            assert reselect.status_code == 200
            assert reselect.json()["authority_id"] == "ap_cdma_puraseva"

            confirm = client.post(
                "/api/complaints/confirm",
                headers=headers,
                json={"analysis_id": aid},
            )
            assert confirm.status_code == 201
            body = confirm.json()
            assert body["status"] == "Awaiting Citizen Action"
            assert body["authority_portal_url"] == "https://cdma.ap.gov.in/"
            assert body["government_id"] is None


def test_error_handling_missing_cloudinary_invalid_image_and_vision_unavailable(test_settings, fake_repo):
    no_cloudinary_settings = test_settings.model_copy(
        update={
            "CLOUDINARY_CLOUD_NAME": "",
            "CLOUDINARY_API_KEY": "",
            "CLOUDINARY_API_SECRET": "",
        }
    )
    with _build_test_client(no_cloudinary_settings, fake_repo) as client:
        headers = _register_and_auth_headers(client, email="err@example.com")

        # 1. Invalid image upload rejected at /analyze
        bad_img = client.post(
            "/api/complaints/analyze",
            headers=headers,
            files={"image": ("fake.jpg", b"not-an-image", "image/jpeg")},
            data={"latitude": "16.501", "longitude": "80.672"},
        )
        assert bad_img.status_code == 422

        # 2. External AI unavailable handled cleanly without leaking secrets
        mock_loc = LocationInfo(
            latitude=16.501,
            longitude=80.672,
            gps_accuracy=10.0,
            formatted_address="Patamata, Vijayawada, Andhra Pradesh",
            city="Vijayawada",
            state="Andhra Pradesh",
        )
        from app.core.exceptions import ExternalServiceError

        with (
            patch("app.api.complaints.reverse_geocode", return_value=mock_loc),
            patch("app.api.complaints.analyze_civic_issue", side_effect=ExternalServiceError("AI vision busy", status_code=503)),
        ):
            ai_down = client.post(
                "/api/complaints/analyze",
                headers=headers,
                files={"image": ("ok.jpg", make_test_image_bytes("JPEG"), "image/jpeg")},
                data={"latitude": "16.501", "longitude": "80.672"},
            )
            assert ai_down.status_code == 503
            assert ai_down.json()["error"] == "EXTERNAL_SERVICE_ERROR"

        # 3. Missing Cloudinary blocks Swachhata API submission honestly
        mock_vision = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "HIGH",
            "confidence": 0.91,
            "description": "Open drain.",
            "visual_evidence": ["Open drain"],
        }
        mock_generated = {
            "issue_type": "open_manhole_or_drain",
            "issue_label": "Open Manholes or Drains",
            "sector": "drainage_sewerage",
            "sector_label": "Drainage & Sewerage",
            "severity": "HIGH",
            "confidence": 0.91,
            "visual_evidence": ["Open drain"],
            "category_id": "10",
            "category_name": "Open Manholes or Drains",
            "latitude": 16.501,
            "longitude": 80.672,
            "gps_accuracy": 10.0,
            "address": mock_loc.formatted_address,
            "formal_description": "Open drain requiring repair.",
            "public_safety_impact": "Hazard to pedestrians.",
            "action_required": "Cover open drain.",
            "suggested_landmark": "Patamata",
        }
        with (
            patch("app.api.complaints.reverse_geocode", return_value=mock_loc),
            patch("app.api.complaints.analyze_civic_issue", return_value=mock_vision),
            patch("app.api.complaints.generate_formal_complaint", return_value=mock_generated),
            patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint") as mock_sw,
        ):
            analyze = client.post(
                "/api/complaints/analyze",
                headers=headers,
                files={"image": ("drain.jpg", make_test_image_bytes("JPEG"), "image/jpeg")},
                data={"latitude": "16.501", "longitude": "80.672"},
            )
            assert analyze.status_code == 200
            confirm = client.post(
                "/api/complaints/confirm",
                headers=headers,
                json={"analysis_id": analyze.json()["analysis_id"]},
            )
            assert confirm.status_code == 201
            data = confirm.json()
            assert data["status"] == "Submission Failed"
            assert data["government_id"] is None
            assert mock_sw.call_count == 0

