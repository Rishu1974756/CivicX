import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.ai.complaint_generator import generate_formal_complaint
from app.ai.vision import analyze_civic_issue
from app.core.exceptions import ConfigurationError, ExternalServiceError
from app.core.image_utils import validate_image_bytes
from app.database.models import LocationInfo, RagSourceReference
from backend_helpers import make_test_image_bytes


def test_gemini_vision_success_and_retry(test_settings):
    img = validate_image_bytes(make_test_image_bytes("JPEG"))

    mock_client = MagicMock()
    transient_err = RuntimeError("503 UNAVAILABLE")
    valid_payload = json.dumps(
        {
            "issue_type": "open_manhole_or_drain",
            "sector": "roads",  # Deliberately wrong sector to verify deterministic taxonomy reconciliation
            "severity": "CRITICAL",
            "confidence": 0.95,
            "description": "Uncovered circular manhole on concrete road.",
            "visual_evidence": ["Open manhole pit", "Cover lying adjacent"],
        }
    )
    mock_client.models.generate_content.side_effect = [
        transient_err,
        SimpleNamespace(text=valid_payload),
    ]

    result = analyze_civic_issue(img, settings=test_settings, gemini_client=mock_client)
    assert result["issue_type"] == "open_manhole_or_drain"
    assert result["sector"] == "drainage_sewerage"  # Reconciled from taxonomy!
    assert result["severity"] == "CRITICAL"
    assert mock_client.models.generate_content.call_count == 2


def test_gemini_vision_rejects_hallucinated_issue_and_missing_key(test_settings):
    img = validate_image_bytes(make_test_image_bytes("JPEG"))
    bad_settings = test_settings.model_copy(update={"GEMINI_API_KEY": ""})
    with pytest.raises(ConfigurationError):
        analyze_civic_issue(img, settings=bad_settings)

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "issue_type": "invented_alien_issue",
                "sector": "garbage",
                "severity": "HIGH",
                "confidence": 0.9,
                "description": "Test",
                "visual_evidence": ["Test"],
            }
        )
    )
    with pytest.raises(ExternalServiceError):
        analyze_civic_issue(img, settings=test_settings, gemini_client=mock_client)


def test_groq_complaint_generator_preserves_verified_fields_and_uses_rag(test_settings):
    captured = {}

    def fake_create(**kwargs):
        captured["messages"] = kwargs["messages"]
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "formal_description": "An open manhole with displaced lid poses an immediate hazard.",
                                "public_safety_impact": "High risk of pedestrian fall and vehicle accident.",
                                "action_required": "Barricade opening and secure cover immediately.",
                                "suggested_landmark": "Near MG Road Junction",
                            }
                        )
                    )
                )
            ]
        )

    mock_groq = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    vision = {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "CRITICAL",
        "confidence": 0.95,
        "description": "Uncovered manhole on street.",
        "visual_evidence": ["Open pit", "Displaced cover"],
    }
    location = LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=18.5,
        formatted_address="MG Road, Vijayawada, 520010, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )
    rag_docs = [
        RagSourceReference(
            authority_id="swachhata_mohua",
            source_name="Integrate_With_Swachhata_App_V2.2.pdf",
            document_type="official_api_pdf",
            page=2,
            snippet="Category 10: Open Manholes or Drains requires complaintLocation and complaintLandmark.",
            score=0.91,
        )
    ]

    result = generate_formal_complaint(
        vision_data=vision,
        location=location,
        authority_name="Swachhata (MoHUA)",
        category_id="10",
        category_name="Open Manholes or Drains",
        required_fields=["complaintLocation", "complaintLandmark", "file"],
        rag_docs=rag_docs,
        settings=test_settings,
        groq_client=mock_groq,
    )

    assert "Integrate_With_Swachhata_App_V2.2.pdf" in captured["messages"][1]["content"]
    assert result["latitude"] == 16.501
    assert result["category_id"] == "10"
    assert result["address"] == location.formatted_address
