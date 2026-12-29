"""Weather Integration Service (Module 8).

Supports optional Open-Meteo live/forecast retrieval when internet is available,
plus an offline district coordinate lookup and manual entry fallback.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple


try:
    import requests
except ImportError:  # pragma: no cover - graceful offline fallback
    requests = None


# Built-in offline coordinate lookup for major agricultural districts
DISTRICT_COORDINATES: Dict[str, Tuple[float, float]] = {
    "krishna": (16.51, 80.64),
    "guntur": (16.30, 80.44),
    "west godavari": (16.71, 81.10),
    "east godavari": (17.00, 81.80),
    "nellore": (14.44, 79.98),
    "prakasam": (15.50, 80.05),
    "kurnool": (15.83, 78.04),
    "anantapur": (14.68, 77.60),
    "chittoor": (13.21, 79.10),
    "siddipet": (18.10, 78.85),
    "warangal": (17.97, 79.59),
    "nizamabad": (18.67, 78.09),
    "karimnagar": (18.43, 79.13),
    "khammam": (17.25, 80.15),
    "nalgonda": (17.05, 79.27),
    "hyderabad": (17.38, 78.49),
    "nagpur": (21.15, 79.09),
    "pune": (18.52, 73.86),
    "bengaluru": (12.97, 77.59),
    "coimbatore": (11.02, 76.96),
    "ludhiana": (30.90, 75.85),
    "indore": (22.72, 75.86),
}


def resolve_coordinates(district_or_location: str) -> Optional[Tuple[float, float, str]]:
    """Lookup coordinates offline first, then optionally via Open-Meteo Geocoding API."""
    key = district_or_location.strip().lower()
    for name, coords in DISTRICT_COORDINATES.items():
        if name in key or key in name:
            return coords[0], coords[1], name.title()

    if requests is not None and key:
        try:
            resp = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": district_or_location.strip(), "count": 1, "language": "en", "format": "json"},
                timeout=6,
            )
            if resp.status_code == 200:
                results = resp.json().get("results") or []
                if results:
                    r0 = results[0]
                    return float(r0["latitude"]), float(r0["longitude"]), r0.get("name", district_or_location)
        except Exception:
            pass
    return None


def fetch_open_meteo_weather(
    location_name: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> Dict[str, Any]:
    """Fetch current weather + 5-day daily forecast from Open-Meteo."""
    if requests is None:
        raise RuntimeError("The 'requests' library is not installed. Use Manual Entry mode.")

    if latitude is None or longitude is None:
        resolved = resolve_coordinates(location_name)
        if resolved is None:
            raise ValueError(f"Could not resolve coordinates for '{location_name}'. Enter latitude/longitude or use Manual Entry.")
        latitude, longitude, resolved_name = resolved
    else:
        resolved_name = location_name

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean",
        "timezone": "auto",
        "forecast_days": 5,
    }
    resp = requests.get(url, params=params, timeout=8)
    resp.raise_for_status()
    payload = resp.json()

    curr = payload.get("current", {})
    daily = payload.get("daily", {})

    forecast_days: List[Dict[str, Any]] = []
    dates = daily.get("time", [])
    tmax = daily.get("temperature_2m_max", [])
    tmin = daily.get("temperature_2m_min", [])
    rain_sum = daily.get("precipitation_sum", [])
    rh_mean = daily.get("relative_humidity_2m_mean", [])

    for i, d in enumerate(dates):
        forecast_days.append({
            "date": d,
            "temp_max": tmax[i] if i < len(tmax) else None,
            "temp_min": tmin[i] if i < len(tmin) else None,
            "precip_mm": rain_sum[i] if i < len(rain_sum) else 0.0,
            "humidity_pct": rh_mean[i] if i < len(rh_mean) else None,
        })

    temp_c = float(curr.get("temperature_2m", 27.0))
    humidity_pct = float(curr.get("relative_humidity_2m", 70.0))
    precip_mm = float(curr.get("precipitation", 0.0))
    wind_kmh = float(curr.get("wind_speed_10m", 0.0))

    total_5d_rain = sum(float(x.get("precip_mm") or 0.0) for x in forecast_days)
    summary = f"5-day forecast rainfall: {total_5d_rain:.1f} mm"

    return {
        "location_name": resolved_name,
        "latitude": latitude,
        "longitude": longitude,
        "temperature_c": temp_c,
        "humidity_pct": humidity_pct,
        "rainfall_mm": precip_mm,
        "wind_kmh": wind_kmh,
        "forecast_summary": summary,
        "forecast_days": forecast_days,
        "data_source_type": "Live",
        "provider_name": "Open-Meteo API",
    }


def fetch_nasa_power_history(
    latitude: float,
    longitude: float,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch daily historic temperature, rainfall and humidity from NASA POWER."""
    if requests is None:
        raise RuntimeError("The 'requests' library is not installed.")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude or longitude is outside the valid range.")

    end = date.fromisoformat(end_date) if end_date else date.today() - timedelta(days=90)
    start = date.fromisoformat(start_date) if start_date else end - timedelta(days=29)
    if start > end:
        raise ValueError("Start date must not be after end date.")
    if (end - start).days > 365:
        raise ValueError("NASA POWER history requests are limited to one year.")

    response = requests.get(
        "https://power.larc.nasa.gov/api/temporal/daily/point",
        params={
            "parameters": "T2M,PRECTOTCORR,RH2M",
            "community": "AG",
            "longitude": longitude,
            "latitude": latitude,
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "format": "JSON",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    parameters = payload.get("properties", {}).get("parameter", {})
    temperatures = parameters.get("T2M", {})
    rainfall = parameters.get("PRECTOTCORR", {})
    humidity = parameters.get("RH2M", {})

    records: List[Dict[str, Any]] = []
    for day, temp in temperatures.items():
        rain = rainfall.get(day)
        rh = humidity.get(day)
        values = (temp, rain, rh)
        if any(value is None or float(value) <= -900 for value in values):
            continue
        records.append({
            "date": f"{day[:4]}-{day[4:6]}-{day[6:8]}",
            "temperature_c": float(temp),
            "rainfall_mm": float(rain),
            "humidity_pct": float(rh),
            "data_source_type": "Historical",
            "provider_name": "NASA POWER API",
        })
    if not records:
        raise ValueError("NASA POWER returned no valid observations for this location and date range.")
    return records
