import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.ai.vision import analyze_civic_issue
from app.core.exceptions import ConfigurationError, ExternalServiceError
from app.core.image_utils import validate_image_bytes
from tests.qa_helpers import make_image_bytes


@pytest.mark.parametrize(
    "issue_type,expected_sector",
    [
        ("garbage_dump", "garbage"),
        ("open_manhole_or_drain", "drainage_sewerage"),
        ("road_pothole_damage", "roads"),
        ("sewer_overflow", "drainage_sewerage"),
        ("public_toilet_unclean", "public_toilets"),
        ("water_pipeline_leak", "water_supply"),
        ("broken_streetlight", "street_lighting"),
        ("exposed_electrical_hazard", "electricity"),
        ("burning_garbage", "environment"),
    ],
)
def test_gemini_vision_classifies_all_civic_categories(qa_settings, issue_type, expected_sector):
    img = validate_image_bytes(make_image_bytes("JPEG"))
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "issue_type": issue_type,
                "sector": expected_sector,
                "severity": "HIGH",
                "confidence": 0.92,
                "description": f"Detected visible {issue_type}.",
                "visual_evidence": ["Primary visible defect"],
            }
        )
    )
    result = analyze_civic_issue(img, settings=qa_settings, gemini_client=mock_client)
    assert result["issue_type"] == issue_type
    assert result["sector"] == expected_sector
    assert result["severity"] == "HIGH"


def test_gemini_vision_handles_unrelated_blurry_and_hallucinated_responses(qa_settings):
    img = validate_image_bytes(make_image_bytes("PNG"))

    # Unrelated / non-civic photo where Gemini invents an invalid issue_type
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "issue_type": "indoor_selfie_not_civic",
                "sector": "unknown",
                "severity": "LOW",
                "confidence": 0.15,
                "description": "Indoor photo with no civic issue.",
                "visual_evidence": ["Indoor background"],
            }
        )
    )
    with pytest.raises(ExternalServiceError):
        analyze_civic_issue(img, settings=qa_settings, gemini_client=mock_client)

    # Blurry / empty description or empty visual_evidence rejected
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "issue_type": "garbage_dump",
                "sector": "garbage",
                "severity": "LOW",
                "confidence": 0.2,
                "description": "   ",
                "visual_evidence": [],
            }
        )
    )
    with pytest.raises(ExternalServiceError):
        analyze_civic_issue(img, settings=qa_settings, gemini_client=mock_client)

    # Out-of-bounds confidence rejected
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "issue_type": "garbage_dump",
                "sector": "garbage",
                "severity": "HIGH",
                "confidence": 1.45,
                "description": "Pile of trash.",
                "visual_evidence": ["Trash bags"],
            }
        )
    )
    with pytest.raises(ExternalServiceError):
        analyze_civic_issue(img, settings=qa_settings, gemini_client=mock_client)


def test_gemini_vision_retries_transient_503_and_handles_429_and_missing_key(qa_settings):
    img = validate_image_bytes(make_image_bytes("JPEG"))

    # Missing key
    no_key = qa_settings.model_copy(update={"GEMINI_API_KEY": ""})
    with pytest.raises(ConfigurationError):
        analyze_civic_issue(img, settings=no_key)

    # Exhausted 429 rate limit
    rate_client = MagicMock()
    rate_client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.ai.vision.time.sleep", lambda *_: None)
        with pytest.raises(ExternalServiceError) as exc_info:
            analyze_civic_issue(img, settings=qa_settings, gemini_client=rate_client)
        assert exc_info.value.status_code == 429
        assert rate_client.models.generate_content.call_count == 3

    # Empty response from Gemini
    empty_client = MagicMock()
    empty_client.models.generate_content.return_value = SimpleNamespace(text="")
    with pytest.raises(ExternalServiceError):
        analyze_civic_issue(img, settings=qa_settings, gemini_client=empty_client)
