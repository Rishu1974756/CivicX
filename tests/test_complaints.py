from datetime import datetime, timezone
import uuid

import chromadb
from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.database.mongodb import MongoRepository
from app.main import create_app
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import ROOT_DIR, DeterministicEmbeddings


@pytest.fixture
def live_db_complaints_client(tmp_path):
    base = get_settings()
    if not base.MONGODB_URI.strip():
        pytest.skip("MONGODB_URI is not set in .env")
    test_db_name = f"one_click_report_test_comp_{uuid.uuid4().hex[:8]}"
    test_settings = base.model_copy(
        update={
            "MONGODB_DB_NAME": test_db_name,
            "JWT_SECRET_KEY": "live-comp-test-jwt-secret-key-at-least-32-chars",
            "KNOWLEDGE_DIR": str(ROOT_DIR / "data" / "knowledge"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
        }
    )
    repo = MongoRepository(test_settings)
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=test_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name=f"live_comp_{uuid.uuid4().hex[:6]}",
        client=chroma_client,
    )
    seed_knowledge_base(kb, test_settings)
    rag = AuthorityRagRetriever(settings=test_settings, knowledge_base=kb, auto_seed=False)
    app = create_app(settings_override=test_settings, repo_override=repo, rag_retriever_override=rag)
    try:
        with TestClient(app) as client:
            yield client, repo
    finally:
        try:
            repo._get_client().drop_database(test_db_name)
        except Exception:
            pass


def _register(client: TestClient, email: str):
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": "Complaint Tester",
            "mobile_number": "9876543210",
            "email": email,
            "password": "StrongPassword@2026",
        },
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user"]


def test_real_atlas_complaint_crud_tracking_and_cross_user_isolation(live_db_complaints_client):
    client, repo = live_db_complaints_client
    headers_a, user_a = _register(client, "comp_a@example.com")
    headers_b, _ = _register(client, "comp_b@example.com")

    now = datetime.now(timezone.utc)
    cid = f"OCR-LIVE-{uuid.uuid4().hex[:8].upper()}"
    saved = repo.insert_complaint(
        {
            "internal_complaint_id": cid,
            "user_id": user_a["id"],
            "government_id": None,
            "authority_id": "ap_cdma_puraseva",
            "authority_name": "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
            "sector": "roads",
            "state": "Andhra Pradesh",
            "city": "Vijayawada",
            "category_id": "AP_ENG_ROAD_01",
            "category_name": "Roads & Potholes Repair (Engineering Wing)",
            "submission_method": "official_portal_handoff",
            "submission_result": {"success": True, "message": "Prepared portal handoff"},
            "authority_portal_url": "https://cdma.ap.gov.in/",
            "handoff_instructions": "Submit on AP CDMA portal.",
            "status": "Awaiting Citizen Action",
            "government_status": "Awaiting manual portal submission by citizen",
            "image_url": None,
            "image_hash": "hash-live-001",
            "image_evidence_status": "CLOUDINARY_NOT_CONFIGURED",
            "latitude": 16.501066,
            "longitude": 80.672676,
            "gps_accuracy": 12.0,
            "address": "MG Road, Vijayawada, Andhra Pradesh",
            "severity": "HIGH",
            "confidence": 0.94,
            "visual_evidence": ["Deep road pothole"],
            "formal_description": "Deep pothole near MG Road junction.",
            "public_safety_impact": "Hazard to two-wheelers.",
            "action_required": "Repair road surface.",
            "landmark": "MG Road Junction",
            "rag_sources": [],
            "created_at": now,
            "updated_at": now,
        }
    )
    assert saved["internal_complaint_id"] == cid

    # Owner lists & views detail
    list_a = client.get("/api/complaints", headers=headers_a)
    assert list_a.status_code == 200
    assert list_a.json()["summary"]["total"] == 1
    assert list_a.json()["complaints"][0]["internal_complaint_id"] == cid

    detail_a = client.get(f"/api/complaints/{cid}", headers=headers_a)
    assert detail_a.status_code == 200
    assert detail_a.json()["formal_description"] == "Deep pothole near MG Road junction."

    # Update complaint tracking status
    updated = repo.update_complaint_tracking(
        cid, user_a["id"], {"status": "Government Resolved", "government_status": "Resolved"}
    )
    assert updated["status"] == "Government Resolved"

    # Missing record -> 404
    assert client.get("/api/complaints/OCR-NONEXISTENT", headers=headers_a).status_code == 404

    # Cross-user access blocked -> 404 and empty list
    assert client.get(f"/api/complaints/{cid}", headers=headers_b).status_code == 404
    assert client.get("/api/complaints", headers=headers_b).json()["summary"]["total"] == 0
