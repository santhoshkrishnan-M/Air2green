"""OpenAQ v3 ground-station client (API key from OPENAQ_API_KEY)."""
from __future__ import annotations

import datetime as dt
import math
import os
import requests

from . import practice_config as PC

SESSION = requests.Session()


def _headers() -> dict:
    key = os.getenv("OPENAQ_API_KEY") or PC.OPENAQ_API_KEY
    return {"X-API-Key": key} if key else {}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearby_stations(lat: float, lon: float, radius_km: float = PC.STATION_RADIUS_KM, limit: int = 20) -> list[dict]:
    """Return PM2.5 stations within radius_km of (lat, lon) sorted by distance."""
    r = SESSION.get(
        f"{PC.OPENAQ_BASE_URL}/locations",
        params={
            "coordinates": f"{lat},{lon}",
            "radius": int(min(radius_km, 25.0) * 1000),
            "parameters_id": 2,
            "limit": limit,
        },
        headers=_headers(),
        timeout=20,
    )
    if not r.ok:
        raise RuntimeError(f"OpenAQ /locations -> HTTP {r.status_code}: {r.text[:160]}")
    out = []
    for loc in r.json().get("results", []):
        coords = loc.get("coordinates") or {}
        if not (coords.get("latitude") and coords.get("longitude")):
            continue
        pm25_sensors = [s["id"] for s in loc.get("sensors", []) if (s.get("parameter") or {}).get("name") == "pm25"]
        if not pm25_sensors:
            continue
        d = haversine_km(lat, lon, coords["latitude"], coords["longitude"])
        out.append({
            "station_id": loc["id"],
            "name": loc.get("name", f"Station {loc['id']}"),
            "lat": coords["latitude"],
            "lon": coords["longitude"],
            "sensor_id": pm25_sensors[0],
            "distance_km": round(d, 2),
        })
    out.sort(key=lambda s: s["distance_km"])
    return out


def station_history(sensor_id: int, hours: int = 48) -> list[dict]:
    """Return hourly [{time_utc, value}] newest-last for a sensor."""
    now = dt.datetime.now(dt.timezone.utc)
    date_from = (now - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = SESSION.get(
        f"{PC.OPENAQ_BASE_URL}/sensors/{sensor_id}/hours",
        params={"date_from": date_from, "limit": 200},
        headers=_headers(),
        timeout=20,
    )
    if not r.ok:
        raise RuntimeError(f"OpenAQ /sensors/{sensor_id}/hours -> HTTP {r.status_code}")
    rows = []
    for item in r.json().get("results", []):
        ts = (item.get("period") or {}).get("datetimeFrom", {}).get("utc")
        val = item.get("value")
        if ts is not None and val is not None:
            rows.append({"time_utc": ts[:13] + ":00", "value": float(val)})
    rows.sort(key=lambda x: x["time_utc"])
    return rows


def age_hours(latest_utc: str | None, now: dt.datetime | None = None) -> float:
    if not latest_utc:
        return 999.0
    now = now or dt.datetime.now(dt.timezone.utc)
    ts = dt.datetime.fromisoformat(latest_utc.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=dt.timezone.utc)
    return max(0.0, (now - ts).total_seconds() / 3600.0)
