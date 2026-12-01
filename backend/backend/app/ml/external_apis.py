import requests
from flask import current_app


def geocode_location(location_text: str):
    """Place name -> (lat, lon) using OpenStreetMap Nominatim (no API key)."""
    resp = requests.get(
        current_app.config["GEOCODING_URL"],
        params={"q": location_text, "format": "json", "limit": 1},
        headers={"User-Agent": "solar-recommender-app"},  # Nominatim requires one
        timeout=15,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


def get_irradiance(lat: float, lon: float) -> float:
    """Annual average solar irradiance (kWh/m2/day) from NASA POWER."""
    resp = requests.get(
        current_app.config["NASA_POWER_URL"],
        params={
            "parameters": "ALLSKY_SFC_SW_DWN",
            "community": "RE",
            "longitude": lon,
            "latitude": lat,
            "format": "JSON",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return float(data["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]["ANN"])
