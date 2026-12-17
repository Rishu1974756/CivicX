from datetime import datetime, timezone
import logging
import math
import threading
import time
from typing import Dict, Optional, Tuple

import requests

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError, ValidationError
from app.database.models import LocationInfo


logger = logging.getLogger(__name__)

# Simple bounded coordinate cache (rounded to ~1.1m precision) to respect Nominatim rate policy
_GEOCODE_CACHE: Dict[Tuple[float, float], LocationInfo] = {}
_MAX_CACHE_SIZE = 256
_NOMINATIM_LOCK = threading.Lock()
_LAST_NOMINATIM_CALL = 0.0
_NOMINATIM_SESSION = requests.Session()


def build_map_links(latitude: float, longitude: float) -> Tuple[str, str]:
    """Build clickable OpenStreetMap and Google Maps browser URLs without requiring paid map APIs."""
    lat_s = f"{float(latitude):.6f}"
    lon_s = f"{float(longitude):.6f}"
    osm_url = f"https://www.openstreetmap.org/?mlat={lat_s}&mlon={lon_s}#map=18/{lat_s}/{lon_s}"
    google_maps_url = f"https://www.google.com/maps?q={lat_s},{lon_s}"
    return osm_url, google_maps_url


def validate_coordinates(latitude: float, longitude: float, gps_accuracy: Optional[float] = None) -> None:
    """Ensure GPS coordinates are finite and within valid geographic bounds."""
    if latitude is None or longitude is None:
        raise ValidationError("GPS latitude and longitude are required.")
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        raise ValidationError("GPS coordinates must be finite numbers.")
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        raise ValidationError("GPS coordinates are out of valid Earth bounds.")
    if abs(latitude) < 1e-6 and abs(longitude) < 1e-6:
        raise ValidationError("Invalid GPS coordinates (0, 0). Please enable real device location.")
    if gps_accuracy is not None:
        if not math.isfinite(gps_accuracy) or gps_accuracy < 0:
            raise ValidationError("GPS accuracy must be a non-negative number.")


def reverse_geocode(
    latitude: float,
    longitude: float,
    settings: Settings,
    gps_accuracy: Optional[float] = None,
    http_get=requests.get,
    location_source: str = "device_gps",
    captured_at: Optional[datetime] = None,
) -> LocationInfo:
    """
    Resolve GPS coordinates into structured address metadata (state, city, district, postcode)
    using OpenStreetMap Nominatim while respecting usage limits, caching, and attribution.
    """
    validate_coordinates(latitude, longitude, gps_accuracy)
    osm_url, google_maps_url = build_map_links(latitude, longitude)

    fast_mode = bool(getattr(settings, "fast_demo_enabled", False))
    precision = 4 if fast_mode else 5
    cache_key = (round(float(latitude), precision), round(float(longitude), precision))
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached.model_copy(
            update={
                "latitude": float(latitude),
                "longitude": float(longitude),
                "gps_accuracy": gps_accuracy,
                "location_source": location_source,
                "captured_at": captured_at or datetime.now(timezone.utc),
                "osm_url": osm_url,
                "google_maps_url": google_maps_url,
            }
        )

    headers = {"User-Agent": settings.NOMINATIM_USER_AGENT}
    params = {
        "lat": latitude,
        "lon": longitude,
        "format": "jsonv2",
        "addressdetails": 1,
        "zoom": 18,
    }

    try:
        # Respect Nominatim 1 req/sec policy for real live HTTP calls and reuse persistent TLS session
        req_timeout = min(settings.HTTP_TIMEOUT_SECONDS, 10.0 if fast_mode else 15.0)
        if http_get is requests.get:
            global _LAST_NOMINATIM_CALL
            with _NOMINATIM_LOCK:
                elapsed = time.monotonic() - _LAST_NOMINATIM_CALL
                if _LAST_NOMINATIM_CALL > 0 and elapsed < 1.0:
                    time.sleep(1.0 - elapsed)
                _LAST_NOMINATIM_CALL = time.monotonic()
            response = _NOMINATIM_SESSION.get(
                settings.NOMINATIM_URL,
                headers=headers,
                params=params,
                timeout=req_timeout,
            )
        else:
            response = http_get(
                settings.NOMINATIM_URL,
                headers=headers,
                params=params,
                timeout=req_timeout,
            )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        logger.warning("Reverse geocoding failed: %s", type(exc).__name__)
        raise ExternalServiceError("Unable to resolve GPS coordinates into an address. Please retry.") from exc
    except ValueError as exc:
        raise ExternalServiceError("Geocoding service returned an invalid response.") from exc

    address = data.get("address") or {}
    city = (
        address.get("city")
        or address.get("town")
        or address.get("municipality")
        or address.get("village")
    )
    district = address.get("state_district") or address.get("county")
    state = address.get("state")
    postcode = address.get("postcode")

    parts = [
        address.get("road"),
        address.get("neighbourhood"),
        address.get("suburb"),
        city,
        postcode,
        state,
    ]
    clean_parts = [str(part).strip() for part in parts if part and str(part).strip()]
    formatted = ", ".join(clean_parts) or data.get("display_name") or f"{latitude:.6f}, {longitude:.6f}"

    location = LocationInfo(
        latitude=float(latitude),
        longitude=float(longitude),
        gps_accuracy=float(gps_accuracy) if gps_accuracy is not None else None,
        location_source=location_source,
        captured_at=captured_at or datetime.now(timezone.utc),
        formatted_address=formatted,
        road=address.get("road"),
        neighbourhood=address.get("neighbourhood"),
        suburb=address.get("suburb"),
        city=city,
        district=district,
        state=state,
        postcode=postcode,
        country_code=address.get("country_code"),
        osm_url=osm_url,
        google_maps_url=google_maps_url,
    )

    if len(_GEOCODE_CACHE) >= _MAX_CACHE_SIZE:
        _GEOCODE_CACHE.clear()
    _GEOCODE_CACHE[cache_key] = location
    return location


def build_manual_location_fallback(
    *,
    latitude: float,
    longitude: float,
    gps_accuracy: Optional[float] = None,
    formatted_address: Optional[str] = None,
    city: Optional[str] = None,
    district: Optional[str] = None,
    state: Optional[str] = None,
    location_source: str = "manual",
) -> LocationInfo:
    """Create a validated LocationInfo when Nominatim is unavailable or citizen provides manual address."""
    validate_coordinates(latitude, longitude, gps_accuracy)
    osm_url, google_maps_url = build_map_links(latitude, longitude)
    fallback_addr = (
        str(formatted_address or "").strip()
        or ", ".join(p for p in (city, district, state) if p)
        or f"Coordinates {latitude:.6f}, {longitude:.6f}"
    )
    return LocationInfo(
        latitude=float(latitude),
        longitude=float(longitude),
        gps_accuracy=float(gps_accuracy) if gps_accuracy is not None else None,
        location_source=location_source,
        captured_at=datetime.now(timezone.utc),
        formatted_address=fallback_addr,
        city=city,
        district=district,
        state=state,
        osm_url=osm_url,
        google_maps_url=google_maps_url,
    )
