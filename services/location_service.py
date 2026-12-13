import logging

import requests

logger = logging.getLogger(__name__)


def reverse_geocode(latitude, longitude):
    """Resolve coordinates using OpenStreetMap's public Nominatim service."""
    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "jsonv2",
                "lat": latitude,
                "lon": longitude,
                "zoom": 18,
            },
            headers={"User-Agent": "SOS-Emergency-System/1.0 (location lookup)"},
            timeout=5,
        )
        response.raise_for_status()
        payload = response.json()
        address = payload.get("display_name") if isinstance(payload, dict) else None
        if address:
            return address[:500]
    except (requests.RequestException, ValueError) as error:
        logger.warning("OpenStreetMap reverse geocoding failed: %s", error)
    return f"Coordinates available ({latitude:.6f}, {longitude:.6f}); address lookup unavailable"
