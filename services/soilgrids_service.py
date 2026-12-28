"""Keyless ISRIC SoilGrids reference data integration."""

from __future__ import annotations

from typing import Any, Dict, Optional

import requests


SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
PROPERTIES = ("phh2o", "soc", "nitrogen", "clay", "sand", "silt", "cec")
DEPTH = "0-5cm"


def fetch_soilgrids_reference(latitude: float, longitude: float) -> Dict[str, Any]:
    """Fetch topsoil map estimates; these are not a replacement for lab testing."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude or longitude is outside the valid range.")
    params = [
        ("lon", longitude),
        ("lat", latitude),
        ("depth", DEPTH),
        ("value", "mean"),
    ]
    params.extend(("property", prop) for prop in PROPERTIES)
    response = requests.get(SOILGRIDS_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    output: Dict[str, Any] = {
        "latitude": latitude,
        "longitude": longitude,
        "depth": DEPTH,
        "source": "ISRIC SoilGrids v2.0",
        "values": {},
    }
    layers = payload.get("properties", {}).get("layers", [])
    for layer in layers:
        name = layer.get("name")
        depth_values = layer.get("depths", [])
        raw = depth_values[0].get("values", {}).get("mean") if depth_values else None
        if raw is None:
            output["values"][name] = None
            continue
        factor = layer.get("unit_measure", {}).get("d_factor", 1) or 1
        output["values"][name] = float(raw) / float(factor)
    for prop in PROPERTIES:
        output["values"].setdefault(prop, None)
    return output
