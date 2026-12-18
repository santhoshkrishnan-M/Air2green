"""Indoor fallback finder (Tier A3) using Overpass leisure=sports_hall|sports_centre."""
from __future__ import annotations

from . import config as C, live, stations as ST


def parse_indoor_elements(elements: list[dict], lat: float, lon: float) -> list[dict]:
    out = []
    for el in elements:
        tags = el.get("tags") or {}
        c = el.get("center") or el
        elat, elon = c.get("lat"), c.get("lon")
        if elat is None or elon is None:
            continue
        out.append({
            "name": tags.get("name", "Indoor Sports Centre"),
            "type": tags.get("leisure", "sports_centre"),
            "lat": elat,
            "lon": elon,
            "distance_km": round(ST.haversine_km(lat, lon, elat, elon), 2),
        })
    out.sort(key=lambda x: x["distance_km"])
    return out[:5]


def find_indoor_options(lat: float, lon: float, radius_m: int = 5000) -> list[dict]:
    q = f"""[out:json][timeout:25];
nwr["leisure"~"^(sports_hall|sports_centre)$"](around:{radius_m},{lat},{lon});
out center tags 30;"""
    for url in C.OVERPASS_URLS:
        try:
            r = live.SESSION.post(url, data={"data": q}, timeout=30)
            r.raise_for_status()
            return parse_indoor_elements(r.json().get("elements", []), lat, lon)
        except Exception:  # noqa: BLE001
            continue
    return []
