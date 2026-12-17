import math
from unittest.mock import MagicMock

import pytest
import requests

from app.core.exceptions import ExternalServiceError, ValidationError
from app.services.gps_service import _GEOCODE_CACHE, reverse_geocode, validate_coordinates


def test_gps_coordinate_bounds_and_optional_accuracy():
    validate_coordinates(16.501066, 80.672676, 15.0)
    validate_coordinates(16.501066, 80.672676, None)

    for bad_lat, bad_lon, bad_acc in [
        (0.0, 0.0, 10.0),
        (95.0, 80.0, 10.0),
        (16.5, 185.0, 10.0),
        (math.nan, 80.0, 10.0),
        (16.5, math.inf, 10.0),
        (16.5, 80.0, -1.0),
        (16.5, 80.0, math.nan),
    ]:
        with pytest.raises(ValidationError):
            validate_coordinates(bad_lat, bad_lon, bad_acc)


def test_reverse_geocode_parses_city_town_state_and_caches(qa_settings):
    _GEOCODE_CACHE.clear()
    calls = {"count": 0}

    def fake_get(url, headers=None, params=None, timeout=None):
        calls["count"] += 1
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {
            "address": {
                "road": "Eluru Road",
                "neighbourhood": "Governorpet",
                "town": "Vijayawada",
                "state_district": "NTR",
                "state": "Andhra Pradesh",
                "postcode": "520002",
                "country_code": "in",
            }
        }
        return resp

    loc1 = reverse_geocode(16.51234, 80.62345, settings=qa_settings, gps_accuracy=20.0, http_get=fake_get)
    loc2 = reverse_geocode(16.51234, 80.62345, settings=qa_settings, gps_accuracy=5.0, http_get=fake_get)

    assert calls["count"] == 1  # Cache hit!
    assert loc1.city == "Vijayawada"
    assert loc1.state == "Andhra Pradesh"
    assert loc1.postcode == "520002"
    assert loc2.gps_accuracy == 5.0


def test_reverse_geocode_timeout_and_invalid_json(qa_settings):
    _GEOCODE_CACHE.clear()

    def timeout_get(*args, **kwargs):
        raise requests.Timeout("Timed out")

    with pytest.raises(ExternalServiceError):
        reverse_geocode(16.501, 80.672, settings=qa_settings, http_get=timeout_get)

    bad_json_resp = MagicMock()
    bad_json_resp.raise_for_status.return_value = None
    bad_json_resp.json.side_effect = ValueError("No JSON")
    with pytest.raises(ExternalServiceError):
        reverse_geocode(16.501, 80.672, settings=qa_settings, http_get=lambda *a, **kw: bad_json_resp)
