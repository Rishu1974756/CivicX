import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.authority.authority_resolver import AuthorityResolver
from app.authority.base_adapter import ConfigDrivenPortalHandoffAdapter
from app.authority.registry import AuthorityRegistry, build_default_registry
from app.core.exceptions import NotFoundError
from app.database.models import LocationInfo


def _loc(state: str, city: str) -> LocationInfo:
    return LocationInfo(
        latitude=16.501,
        longitude=80.672,
        gps_accuracy=10.0,
        formatted_address=f"MG Road, {city}, {state}",
        city=city,
        state=state,
    )


def test_resolver_deterministic_routing_across_states_and_sectors(qa_settings):
    resolver = AuthorityResolver(build_default_registry())

    # Sanitation in AP -> Swachhata primary when configured, AP CDMA & CPGRAMS also eligible
    sw = resolver.resolve("garbage_dump", "garbage", _loc("Andhra Pradesh", "Vijayawada"), qa_settings)
    assert sw.primary.authority_id == "swachhata_mohua"
    assert sw.primary.category_id == "3"
    assert [c.authority_id for c in sw.eligible_authorities] == ["swachhata_mohua", "ap_cdma_puraseva", "cpgrams_national"]

    # Roads in AP -> AP CDMA primary, Swachhata excluded (potholes not in Swachhata)
    ap = resolver.resolve("road_pothole_damage", "roads", _loc("Andhra Pradesh", "Guntur"), qa_settings)
    assert ap.primary.authority_id == "ap_cdma_puraseva"
    assert ap.primary.category_id == "AP_ENG_ROAD_01"

    # Electricity in Karnataka -> CPGRAMS fallback (AP CDMA excludes Karnataka)
    ka = resolver.resolve("exposed_electrical_hazard", "electricity", _loc("Karnataka", "Bengaluru"), qa_settings)
    assert ka.primary.authority_id == "cpgrams_national"


def test_resolver_new_sector_and_new_city_adapter_extensibility(tmp_path: Path, qa_settings):
    registry = build_default_registry()
    bbmp_cfg = tmp_path / "bbmp_bengaluru.json"
    bbmp_cfg.write_text(
        json.dumps(
            {
                "authority_id": "bbmp_sahaaya",
                "authority_name": "BBMP Sahaaya 2.0 (Bengaluru)",
                "level": "municipal",
                "states": ["Karnataka"],
                "cities": ["Bengaluru"],
                "supported_sectors": ["street_lighting", "roads", "water_supply"],
                "category_mappings": {
                    "broken_streetlight": {
                        "category_id": "BBMP_SL_09",
                        "category_name": "Ward Streetlight Maintenance",
                        "sector": "street_lighting",
                    }
                },
                "sector_fallbacks": {},
                "required_fields": ["address", "formal_description"],
                "auth_requirements": {"auth_type": "citizen_portal_login", "env_vars": []},
                "submission_method": "official_portal_handoff",
                "supports_status_retrieval": False,
                "official_documentation_ref": "BBMP Citizen Guide",
                "official_portal_url": "https://bbmp.gov.in/",
                "priority": 95,
            }
        ),
        encoding="utf-8",
    )
    registry.register(ConfigDrivenPortalHandoffAdapter(bbmp_cfg))
    resolver = AuthorityResolver(registry)

    res = resolver.resolve("broken_streetlight", "street_lighting", _loc("Karnataka", "Bengaluru"), qa_settings)
    assert res.primary.authority_id == "bbmp_sahaaya"
    assert res.primary.category_id == "BBMP_SL_09"


def test_resolver_raises_when_no_authority_supports_sector(qa_settings):
    empty_reg = AuthorityRegistry()
    resolver = AuthorityResolver(empty_reg)
    with pytest.raises(NotFoundError):
        resolver.resolve("road_pothole_damage", "roads", _loc("Goa", "Panaji"), qa_settings)


def test_authorities_api_endpoints(qa_client):
    auths = qa_client.get("/api/authorities")
    assert auths.status_code == 200
    assert auths.json()["total"] >= 3

    secs = qa_client.get("/api/authorities/sectors")
    assert secs.status_code == 200
    assert len(secs.json()["sectors"]) == 9

    resolved = qa_client.post(
        "/api/authorities/resolve",
        json={
            "issue_type": "road_pothole_damage",
            "latitude": 16.501,
            "longitude": 80.672,
            "state": "Andhra Pradesh",
            "city": "Vijayawada",
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolution"]["primary"]["authority_id"] == "ap_cdma_puraseva"

    bad = qa_client.post(
        "/api/authorities/resolve",
        json={"issue_type": "fake_issue", "latitude": 16.501, "longitude": 80.672, "state": "AP", "city": "VJA"},
    )
    assert bad.status_code == 422

    # Resolve via reverse_geocode fallback when state/city omitted
    with patch("app.api.authorities.reverse_geocode", return_value=_loc("Andhra Pradesh", "Vijayawada")):
        geo_res = qa_client.post(
            "/api/authorities/resolve",
            json={"issue_type": "open_manhole_or_drain", "latitude": 16.501, "longitude": 80.672},
        )
        assert geo_res.status_code == 200
        assert geo_res.json()["resolution"]["primary"]["authority_id"] == "swachhata_mohua"
