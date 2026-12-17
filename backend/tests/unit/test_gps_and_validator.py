from unittest.mock import MagicMock

import pytest
import requests

from app.ai.validator import validate_prepared_complaint
from app.core.exceptions import ExternalServiceError, ValidationError
from app.services.gps_service import _GEOCODE_CACHE, reverse_geocode, validate_coordinates


def test_coordinate_validation():
    validate_coordinates(16.501, 80.672, 25.0)
    validate_coordinates(16.501, 80.672, None)

    with pytest.raises(ValidationError):
        validate_coordinates(0.0, 0.0)
    with pytest.raises(ValidationError):
        validate_coordinates(91.0, 80.0)
    with pytest.raises(ValidationError):
        validate_coordinates(16.5, -181.0)
    with pytest.raises(ValidationError):
        validate_coordinates(16.5, 80.0, -5.0)


def test_reverse_geocode_structured_fields_and_error(test_settings):
    _GEOCODE_CACHE.clear()
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "address": {
            "road": "MG Road",
            "suburb": "Patamata",
            "city": "Vijayawada",
            "state_district": "NTR",
            "state": "Andhra Pradesh",
            "postcode": "520010",
            "country_code": "in",
        }
    }

    loc = reverse_geocode(16.5011, 80.6725, settings=test_settings, gps_accuracy=None, http_get=lambda *a, **kw: mock_resp)
    assert loc.city == "Vijayawada"
    assert loc.state == "Andhra Pradesh"
    assert loc.postcode == "520010"
    assert loc.gps_accuracy is None
    assert "Vijayawada" in loc.formatted_address

    _GEOCODE_CACHE.clear()

    def timeout_get(*args, **kwargs):
        raise requests.Timeout("Nominatim timed out")

    with pytest.raises(ExternalServiceError):
        reverse_geocode(16.5011, 80.6725, settings=test_settings, http_get=timeout_get)


def test_validator_handles_none_gps_accuracy():
    vision = {
        "issue_type": "open_manhole_or_drain",
        "sector": "drainage_sewerage",
        "severity": "CRITICAL",
        "confidence": 0.96,
    }
    complaint = {
        "issue_type": "open_manhole_or_drain",
        "sector": "drainage_sewerage",
        "category_id": "10",
        "category_name": "Open Manholes or Drains",
        "severity": "CRITICAL",
        "latitude": 16.501,
        "longitude": 80.672,
        "gps_accuracy": None,
        "address": "MG Road, Vijayawada, Andhra Pradesh",
        "formal_description": "Open manhole observed on public concrete road.",
        "public_safety_impact": "Severe risk of fall injury to pedestrians.",
        "action_required": "Install warning barriers and replace manhole lid immediately.",
        "confidence": 0.96,
    }
    res = validate_prepared_complaint(
        complaint=complaint,
        original_vision_data=vision,
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=None,
        address="MG Road, Vijayawada, Andhra Pradesh",
    )
    assert res["valid"] is True

    bad = dict(complaint, gps_accuracy=-10.0)
    with pytest.raises(ValidationError):
        validate_prepared_complaint(bad, vision, 16.501, 80.672, -10.0, complaint["address"])
