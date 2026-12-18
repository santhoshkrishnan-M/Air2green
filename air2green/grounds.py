"""Ground-level PM2.5 blending, confidence scoring, and CPCB AQI mapping."""
from __future__ import annotations

import math

from . import forecast_ml, ml_features as MF, practice_config as PC, response, sensor_checks


def station_weight(distance_km: float, age_hours: float) -> float:
    return (1.0 / ((distance_km + 0.5) ** 2)) * math.exp(-age_hours / 3.0)


def confidence_for(nearest_km: float | None, age_hours: float | None, band_width: float) -> tuple[str, str]:
    if nearest_km is None or age_hours is None or age_hours > PC.STALE_STATION_HOURS:
        reason = "no station within 15 km reported in the last 6 h; using CAMS fallback"
        return "Low", reason
    if nearest_km <= 5.0 and age_hours <= 1.5 and band_width <= 60.0:
        return "High", f"nearest station {nearest_km:.1f} km away, reported {age_hours:.1f} h ago"
    if nearest_km <= 12.0 and age_hours <= 3.5:
        return "Medium", f"nearest station {nearest_km:.1f} km away, reported {age_hours:.1f} h ago"
    return "Low", f"nearest station {nearest_km:.1f} km away, last reported {age_hours:.1f} h ago"


def blend_ground_forecast(ground: dict, stations_with_obs: list[dict], cams_series: dict) -> dict:
    """Blend nearby non-flagged station forecasts for one ground, or fall back to CAMS."""
    usable = []
    for st in stations_with_obs:
        if st.get("distance_km", 999) > PC.STATION_RADIUS_KM:
            continue
        chk = sensor_checks.check_series(st.get("history_values", []))
        st["flagged"] = chk["flagged"]
        st["flag_reason"] = chk["reason"]
        if chk["flagged"] or st.get("age_hours", 999) > PC.STALE_STATION_HOURS:
            continue
        r3, r24 = MF.rolling_stats(chk["clean_values"])
        preds = forecast_ml.predict_station_24h(
            cams_series=cams_series,
            last_obs_pm25=chk["clean_values"][-1],
            obs_age_hours=st["age_hours"],
            roll_3h=r3,
            roll_24h=r24,
        )
        w = station_weight(st["distance_km"], st["age_hours"])
        usable.append({"station": st, "weight": w, "preds": preds})

    scale = response.scale_for("IN")
    hourly = []

    if not usable:
        fallback = forecast_ml.predict_station_24h(cams_series, None, 99.0, None, None)
        for h_row in fallback:
            b = response.band(h_row["q50"], scale)
            hourly.append({**h_row, "band": b["name"] if b else None, "lvl": b["lvl"] if b else 0})
        conf, reason = confidence_for(None, None, 999.0)
        return {
            "ground": ground,
            "hourly": hourly,
            "confidence": conf,
            "confidence_reason": reason,
            "stations_used": [],
            "fallback": True,
        }

    total_w = sum(u["weight"] for u in usable)
    nearest = min(usable, key=lambda u: u["station"]["distance_km"])["station"]

    for i in range(PC.MODEL_HORIZONS):
        q10 = round(sum(u["preds"][i]["q10"] * u["weight"] for u in usable) / total_w, 1)
        q50 = round(sum(u["preds"][i]["q50"] * u["weight"] for u in usable) / total_w, 1)
        q90 = round(sum(u["preds"][i]["q90"] * u["weight"] for u in usable) / total_w, 1)
        base = usable[0]["preds"][i]
        b = response.band(q50, scale)
        hourly.append({
            "horizon": base["horizon"],
            "time": base["time"],
            "q10": q10,
            "q50": q50,
            "q90": q90,
            "why": base["why"],
            "visibility": base["visibility"],
            "wind": base["wind"],
            "blh": base["blh"],
            "pm10": base["pm10"],
            "dust": base["dust"],
            "co": base["co"],
            "band": b["name"] if b else None,
            "lvl": b["lvl"] if b else 0,
        })

    avg_width = sum(h["q90"] - h["q10"] for h in hourly) / len(hourly)
    conf, reason = confidence_for(nearest["distance_km"], nearest["age_hours"], avg_width)
    return {
        "ground": ground,
        "hourly": hourly,
        "confidence": conf,
        "confidence_reason": reason,
        "stations_used": [u["station"] for u in usable],
        "fallback": False,
    }
