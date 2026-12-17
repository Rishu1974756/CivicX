import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import chromadb
from fastapi.testclient import TestClient

from app.ai.complaint_generator import clear_complaint_draft_cache, generate_formal_complaint
from app.ai.vision import analyze_civic_issue, clear_vision_cache
from app.authority.registry import build_default_registry
from app.core.image_utils import validate_image_bytes
from app.database.models import LocationInfo
from app.main import create_app
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import DeterministicEmbeddings, InMemoryRepository, make_image_bytes


def test_fast_demo_mode_switches_models_and_dimensions(qa_settings):
    fast = qa_settings.model_copy(
        update={
            "FAST_DEMO_MODE": True,
            "GEMINI_MODEL": "gemini-2.5-flash",
            "FAST_DEMO_GEMINI_MODEL": "gemini-3.1-flash-lite",
            "GROQ_MODEL": "openai/gpt-oss-120b",
            "FAST_DEMO_GROQ_MODEL": "openai/gpt-oss-20b",
        }
    )
    assert fast.fast_demo_enabled is True
    assert fast.effective_gemini_model == "gemini-3.1-flash-lite"
    assert fast.effective_groq_model == "openai/gpt-oss-20b"
    assert fast.effective_ai_image_dimension == 960

    normal = fast.model_copy(update={"FAST_DEMO_MODE": False})
    assert normal.fast_demo_enabled is False
    assert normal.effective_gemini_model == "gemini-2.5-flash"
    assert normal.effective_groq_model == "openai/gpt-oss-120b"
    assert normal.effective_ai_image_dimension == 1600


def test_rag_warmup_and_query_cache_invalidation(qa_settings, tmp_path):
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=str(tmp_path / "chroma_fast"),
        embedding_function=DeterministicEmbeddings(),
        collection_name="fast_rag_cache_test",
        client=chroma_client,
    )
    seed_knowledge_base(kb, qa_settings)
    retriever = AuthorityRagRetriever(settings=qa_settings, knowledge_base=kb, auto_seed=False)
    assert retriever.warmup() > 0

    first = retriever.retrieve_for_authority("ap_cdma_puraseva", "road pothole repair", top_k=3, snippet_max_len=360)
    assert first.status == "retrieved"
    assert len(first.sources) <= 3

    # Cache hit returns identical result cleanly without calling similarity search again
    import pytest

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(kb, "query_authority", lambda **kw: (_ for _ in ()).throw(AssertionError("Cache missed!")))
        second = retriever.retrieve_for_authority("ap_cdma_puraseva", "road pothole repair", top_k=3, snippet_max_len=360)
        assert second.status == "retrieved"
        assert len(second.sources) == len(first.sources)


def test_groq_reasoning_effort_fallback_when_rejected(qa_settings):
    clear_complaint_draft_cache()
    calls = {"n": 0}

    def fake_create(**kwargs):
        calls["n"] += 1
        if "reasoning_effort" in kwargs:
            raise TypeError("unexpected keyword argument 'reasoning_effort'")
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "subject": "Road Repair Request",
                                "formal_description": "Pothole at MG Road needs patching.",
                                "public_safety_impact": "Risk to two-wheelers.",
                                "action_required": "Repair road surface.",
                                "suggested_landmark": "MG Road Junction",
                            }
                        )
                    )
                )
            ]
        )

    fake_groq = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    loc = LocationInfo(latitude=16.5062, longitude=80.6480, formatted_address="MG Road, Vijayawada", city="Vijayawada", state="Andhra Pradesh")
    vision = {
        "issue_type": "road_pothole_damage",
        "issue_label": "Potholes or Road Surface Damage",
        "sector": "roads",
        "sector_label": "Road Damage & Footpaths",
        "severity": "HIGH",
        "confidence": 0.95,
        "visual_evidence": ["Deep pothole"],
        "description": "Large pothole on main road.",
    }
    res = generate_formal_complaint(
        vision_data=vision,
        location=loc,
        authority_name="AP CDMA",
        category_id="ROAD_01",
        category_name="Road Repair",
        required_fields=["address"],
        rag_docs=[],
        settings=qa_settings.model_copy(update={"FAST_DEMO_MODE": True}),
        groq_client=fake_groq,
    )
    assert calls["n"] == 2
    assert res["subject"] == "Road Repair Request"


def test_analyze_runs_concurrently_and_streams_ndjson_progress(qa_settings, tmp_path, monkeypatch):
    clear_vision_cache()
    clear_complaint_draft_cache()
    repo = InMemoryRepository()
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=str(tmp_path / "chroma_stream"),
        embedding_function=DeterministicEmbeddings(),
        collection_name="stream_rag_test",
        client=chroma_client,
    )
    seed_knowledge_base(kb, qa_settings)
    retriever = AuthorityRagRetriever(settings=qa_settings, knowledge_base=kb, auto_seed=False)

    fast_settings = qa_settings.model_copy(update={"FAST_DEMO_MODE": True, "APP_ENV": "test"})
    app = create_app(settings_override=fast_settings, repo_override=repo, rag_retriever_override=retriever)

    # Sleep 0.25s in BOTH reverse_geocode and analyze_civic_issue; concurrent execution should finish near ~0.25s, not 0.50s
    def slow_geocode(latitude, longitude, settings, **kwargs):
        time.sleep(0.25)
        return LocationInfo(
            latitude=latitude,
            longitude=longitude,
            formatted_address="MG Road, Vijayawada, Andhra Pradesh",
            city="Vijayawada",
            state="Andhra Pradesh",
        )

    def slow_vision(image, settings, **kwargs):
        time.sleep(0.25)
        return {
            "is_civic_issue": True,
            "sector": "roads",
            "sector_label": "Road Damage & Footpaths",
            "issue_type": "road_pothole_damage",
            "issue_label": "Potholes or Road Surface Damage",
            "severity": "HIGH",
            "confidence": 0.97,
            "visual_evidence": ["Deep pothole"],
            "description": "Large pothole along asphalt carriageway.",
            "safety_concern": "Traffic hazard",
            "needs_more_info": False,
            "additional_info_prompt": None,
        }

    def fake_groq(**kwargs):
        v = kwargs["vision_data"]
        loc = kwargs["location"]
        return {
            "issue_type": v["issue_type"],
            "issue_label": v["issue_label"],
            "sector": v["sector"],
            "sector_label": v["sector_label"],
            "severity": v["severity"],
            "confidence": v["confidence"],
            "visual_evidence": v["visual_evidence"],
            "category_id": str(kwargs["category_id"]),
            "category_name": str(kwargs["category_name"]),
            "latitude": float(loc.latitude),
            "longitude": float(loc.longitude),
            "gps_accuracy": loc.gps_accuracy,
            "address": loc.formatted_address,
            "subject": "Repair Pothole on MG Road",
            "formal_description": "Please repair the deep pothole on MG Road, Vijayawada.",
            "public_safety_impact": "Two-wheeler skid hazard.",
            "action_required": "Patch pothole promptly.",
            "suggested_landmark": "MG Road",
            "language": "en",
        }

    monkeypatch.setattr("app.api.complaints.reverse_geocode", slow_geocode)
    monkeypatch.setattr("app.api.complaints.analyze_civic_issue", slow_vision)
    monkeypatch.setattr("app.api.complaints.generate_formal_complaint", fake_groq)

    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={"full_name": "Speed Tester", "mobile_number": "9876543210", "email": "speed@example.com", "password": "Password123!"},
        )
        token = reg.json()["access_token"]
        img_bytes = make_image_bytes("JPEG", size=(1400, 1000))

        t0 = time.perf_counter()
        stream_resp = client.post(
            "/api/complaints/analyze",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/x-ndjson, application/json"},
            data={"latitude": "16.5062", "longitude": "80.6480", "language": "en"},
            files={"image": ("road.jpg", img_bytes, "image/jpeg")},
        )
        elapsed_stream = time.perf_counter() - t0
        assert stream_resp.status_code == 200
        assert "application/x-ndjson" in stream_resp.headers["content-type"]
        events = [json.loads(line) for line in stream_resp.text.strip().splitlines() if line.strip()]
        stages = [(e["stage"], e["status"]) for e in events]
        assert ("optimizing_photo", "completed") in stages
        assert ("detecting_location", "completed") in stages
        assert ("identifying_problem", "completed") in stages
        assert ("finding_authority", "completed") in stages
        assert ("retrieving_rag", "completed") in stages
        assert ("preparing_complaint", "completed") in stages
        assert stages[-1] == ("complete", "completed")
        complete_draft = events[-1]["draft"]
        assert complete_draft["timings_ms"]["fast_demo_mode"] is True
        assert complete_draft["image_width"] <= 960
        # Concurrent execution cuts 0.25s + 0.25s down to ~0.25s instead of sequential 0.50s+
        assert elapsed_stream < 0.45 or complete_draft["timings_ms"]["total_ms"] < 450

        # Standard JSON client also works seamlessly with identical pipeline
        json_resp = client.post(
            "/api/complaints/analyze",
            headers={"Authorization": f"Bearer {token}"},
            data={"latitude": "16.5062", "longitude": "80.6480", "language": "en"},
            files={"image": ("road.jpg", img_bytes, "image/jpeg")},
        )
        assert json_resp.status_code == 200
        assert json_resp.json()["timings_ms"]["total_ms"] > 0
