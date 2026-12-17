import json
from types import SimpleNamespace

import pytest

from app.ai.complaint_generator import generate_formal_complaint
from app.core.exceptions import ConfigurationError, ExternalServiceError
from app.database.models import LocationInfo, RagSourceReference


def _sample_vision():
    return {
        "issue_type": "road_pothole_damage",
        "issue_label": "Potholes or Road Surface Damage",
        "sector": "roads",
        "sector_label": "Road Damage & Footpaths",
        "severity": "HIGH",
        "confidence": 0.91,
        "description": "Deep water-filled pothole across vehicle lane.",
        "visual_evidence": ["Deep asphalt crater", "Exposed aggregate"],
    }


def _sample_location():
    return LocationInfo(
        latitude=16.501066,
        longitude=80.672676,
        gps_accuracy=14.5,
        formatted_address="Benz Circle, Vijayawada, 520010, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )


def test_groq_preserves_verified_fields_even_if_llm_tries_to_override(qa_settings):
    captured = {}

    def fake_create(**kwargs):
        captured["prompt"] = kwargs["messages"][1]["content"]
        # Simulate LLM returning extra/invented metadata fields; generator must ignore them
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "formal_description": "A deep pothole on Benz Circle carriageway threatens motorists.",
                                "public_safety_impact": "Risk of two-wheeler skids and sudden braking collisions.",
                                "action_required": "Fill and resurface the damaged carriageway section immediately.",
                                "suggested_landmark": "Near Benz Circle Flyover",
                                "latitude": 99.999,
                                "category_id": "FAKE_999",
                                "address": "Invented Fake City",
                            }
                        )
                    )
                )
            ]
        )

    mock_groq = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    rag_docs = [
        RagSourceReference(
            authority_id="ap_cdma_puraseva",
            source_name="ap_cdma_citizen_guide.md",
            document_type="portal_handoff_guide",
            snippet="Provide exact locality, landmark, and GPS coordinates for road repairs.",
            score=0.88,
        )
    ]

    result = generate_formal_complaint(
        vision_data=_sample_vision(),
        location=_sample_location(),
        authority_name="AP CDMA / Puraseva",
        category_id="AP_ENG_ROAD_01",
        category_name="Roads & Potholes Repair (Engineering Wing)",
        required_fields=["address", "formal_description"],
        rag_docs=rag_docs,
        settings=qa_settings,
        groq_client=mock_groq,
    )

    assert "ap_cdma_citizen_guide.md" in captured["prompt"]
    assert result["latitude"] == 16.501066
    assert result["longitude"] == 80.672676
    assert result["category_id"] == "AP_ENG_ROAD_01"
    assert result["address"] == "Benz Circle, Vijayawada, 520010, Andhra Pradesh"
    assert result["formal_description"].startswith("A deep pothole")


def test_groq_handles_missing_key_malformed_json_and_incomplete_fields(qa_settings):
    no_key = qa_settings.model_copy(update={"GROQ_API_KEY": ""})
    with pytest.raises(ConfigurationError):
        generate_formal_complaint(
            _sample_vision(), _sample_location(), "AP CDMA", "1", "Roads", [], settings=no_key
        )

    bad_json_groq = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kw: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="not valid json"))]
                )
            )
        )
    )
    with pytest.raises(ExternalServiceError):
        generate_formal_complaint(
            _sample_vision(), _sample_location(), "AP CDMA", "1", "Roads", [], settings=qa_settings, groq_client=bad_json_groq
        )

    incomplete_groq = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kw: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({"formal_description": "Only one"})))]
                )
            )
        )
    )
    with pytest.raises(ExternalServiceError):
        generate_formal_complaint(
            _sample_vision(), _sample_location(), "AP CDMA", "1", "Roads", [], settings=qa_settings, groq_client=incomplete_groq
        )
