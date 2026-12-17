import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import requests

from app.authority.adapters.swachhata.adapter import SwachhataAdapter
from app.authority.authority_resolver import AuthorityResolver
from app.authority.base_adapter import ConfigDrivenPortalHandoffAdapter
from app.authority.registry import AuthorityRegistry, build_default_registry
from app.authority.schemas import IntegrationMethod, SubmissionContext
from app.core.exceptions import NotFoundError
from app.database.models import ComplaintStatus, LocationInfo


def _location(state: str, city: str) -> LocationInfo:
    return LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=20.0,
        formatted_address=f"Main Road, {city}, {state}",
        city=city,
        state=state,
    )


def test_authority_resolver_selects_swachhata_for_sanitation_and_ap_cdma_for_roads(test_settings):
    registry = build_default_registry()
    resolver = AuthorityResolver(registry)

    sanitation = resolver.resolve(
        issue_type="open_manhole_or_drain",
        sector="drainage_sewerage",
        location=_location("Andhra Pradesh", "Vijayawada"),
        settings=test_settings,
    )
    assert sanitation.primary.authority_id == "swachhata_mohua"
    assert sanitation.primary.category_id == "10"
    eligible_ids = [c.authority_id for c in sanitation.eligible_authorities]
    assert "ap_cdma_puraseva" in eligible_ids
    assert "cpgrams_national" in eligible_ids

    roads_ap = resolver.resolve(
        issue_type="road_pothole_damage",
        sector="roads",
        location=_location("Andhra Pradesh", "Vijayawada"),
        settings=test_settings,
    )
    assert roads_ap.primary.authority_id == "ap_cdma_puraseva"
    assert roads_ap.primary.submission_method == IntegrationMethod.OFFICIAL_PORTAL_HANDOFF
    assert "swachhata_mohua" not in [c.authority_id for c in roads_ap.eligible_authorities]

    roads_delhi = resolver.resolve(
        issue_type="road_pothole_damage",
        sector="roads",
        location=_location("Delhi", "New Delhi"),
        settings=test_settings,
    )
    assert roads_delhi.primary.authority_id == "cpgrams_national"
    assert "ap_cdma_puraseva" not in [c.authority_id for c in roads_delhi.eligible_authorities]


def test_adding_new_authority_and_new_sector_via_config_only(tmp_path: Path, test_settings):
    registry = build_default_registry()
    new_cfg = tmp_path / "ghmc_telangana.json"
    new_cfg.write_text(
        json.dumps(
            {
                "authority_id": "ghmc_hyderabad",
                "authority_name": "GHMC MyGHMC Portal",
                "level": "municipal",
                "states": ["Telangana"],
                "cities": ["Hyderabad"],
                "supported_sectors": ["street_lighting", "roads"],
                "category_mappings": {
                    "broken_streetlight": {
                        "category_id": "GHMC_SL_101",
                        "category_name": "Street Light Repair",
                        "sector": "street_lighting",
                    }
                },
                "sector_fallbacks": {},
                "required_fields": ["address", "formal_description"],
                "auth_requirements": {"auth_type": "citizen_portal_login", "env_vars": []},
                "submission_method": "official_portal_handoff",
                "supports_status_retrieval": False,
                "official_documentation_ref": "GHMC Citizen Charter",
                "official_portal_url": "https://igs.ghmc.gov.in/",
                "priority": 95,
            }
        ),
        encoding="utf-8",
    )
    registry.register(ConfigDrivenPortalHandoffAdapter(new_cfg))
    resolver = AuthorityResolver(registry)

    res = resolver.resolve(
        issue_type="broken_streetlight",
        sector="street_lighting",
        location=_location("Telangana", "Hyderabad"),
        settings=test_settings,
    )
    assert res.primary.authority_id == "ghmc_hyderabad"
    assert res.primary.category_id == "GHMC_SL_101"


def test_swachhata_adapter_submission_and_status_sync(test_settings):
    captured = {}

    def fake_post(url, params=None, headers=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        resp = MagicMock()
        resp.ok = True
        resp.status_code = 201
        resp.json.return_value = {
            "httpCode": 201,
            "code": 2001,
            "message": "Complaint saved successfully",
            "complaint": {"generic_id": "W03000C28597596"},
        }
        return resp

    def fake_get(url, params=None, headers=None, timeout=None):
        resp = MagicMock()
        resp.ok = True
        if params["status"] == 3:
            resp.json.return_value = {
                "httpCode": 200,
                "complaints": [
                    {
                        "complaintId": 28597596,
                        "complaintGenericId": "W03000C28597596",
                        "status": 3,
                        "wardName": "Ward 12",
                    }
                ],
            }
        else:
            resp.json.return_value = {"httpCode": 200, "complaints": []}
        return resp

    mock_http = MagicMock()
    mock_http.post.side_effect = fake_post
    mock_http.get.side_effect = fake_get

    adapter = SwachhataAdapter(http_client=mock_http)
    ctx = SubmissionContext(
        internal_complaint_id="OCR-20261211-ABC12345",
        category_id="10",
        category_name="Open Manholes or Drains",
        sector="drainage_sewerage",
        formal_description="Open manhole on main road creating safety hazard.",
        public_safety_impact="Pedestrian fall hazard.",
        action_required="Install barricade and restore cover.",
        landmark="Near Central Market",
        location=_location("Andhra Pradesh", "Vijayawada"),
        image_url="https://res.cloudinary.com/demo/image/upload/v1/manhole.jpg",
        user_id="user-1",
        full_name="Test Citizen",
        mobile_number="+91 9876543210",
        email="citizen@example.com",
    )

    outcome = adapter.submit_complaint(ctx, test_settings)
    assert outcome.success is True
    assert outcome.status == ComplaintStatus.SUBMITTED
    assert outcome.government_id == "W03000C28597596"
    assert captured["params"]["categoryId"] == 10
    assert captured["params"]["mobileNumber"] == "9876543210"
    assert "Open manhole on main road" in captured["params"]["complaintLandmark"]

    # Missing credentials never fake success
    no_creds = test_settings.model_copy(update={"SWACHHATA_ACCESS_KEY": ""})
    fail_outcome = adapter.submit_complaint(ctx, no_creds)
    assert fail_outcome.success is False
    assert fail_outcome.status == ComplaintStatus.SUBMISSION_FAILED

    # Status sync
    sync_outcome = adapter.fetch_status("W03000C28597596", {"id": "user-1"}, test_settings)
    assert sync_outcome.supported is True
    assert sync_outcome.status == ComplaintStatus.GOV_ASSIGNED
    assert sync_outcome.government_status == "Assigned to Engineer"


def test_swachhata_timeout_handling(test_settings):
    mock_http = MagicMock()
    mock_http.post.side_effect = requests.Timeout("Connection timed out")
    adapter = SwachhataAdapter(http_client=mock_http)
    ctx = SubmissionContext(
        internal_complaint_id="OCR-1",
        category_id="10",
        category_name="Open Manholes or Drains",
        sector="drainage_sewerage",
        formal_description="Open manhole.",
        public_safety_impact="Fall risk.",
        action_required="Cover manhole.",
        landmark="Main Road",
        location=_location("Andhra Pradesh", "Vijayawada"),
        image_url="https://res.cloudinary.com/demo/image/upload/v1/manhole.jpg",
        user_id="u1",
        full_name="Test User",
        mobile_number="9876543210",
        email="u1@example.com",
    )
    outcome = adapter.submit_complaint(ctx, test_settings)
    assert outcome.success is False
    assert outcome.status == ComplaintStatus.SUBMISSION_FAILED
    assert mock_http.post.call_count == 2


def test_registry_missing_authority_raises():
    reg = AuthorityRegistry()
    with pytest.raises(NotFoundError):
        reg.get("nonexistent_authority")
