"""LightGBM quantile inference + plain-language pred_contrib explanations."""
from __future__ import annotations

import os
from functools import lru_cache

from . import ml_features as MF
from . import practice_config as PC


@lru_cache(maxsize=1)
def _load_boosters() -> dict | None:
    try:
        import lightgbm as lgb
    except ImportError:
        return None
    paths = {q: os.path.join(PC.MODEL_DIR, f"lgbm_q{int(round(q * 100))}.txt") for q in PC.QUANTILES}
    if not all(os.path.exists(p) for p in paths.values()):
        return None
    return {q: lgb.Booster(model_file=p) for q, p in paths.items()}


def explain_contrib(contribs: list[float], hour: int) -> str:
    """Turn top 2 LightGBM pred_contrib factors into a plain-language sentence."""
    # Exclude bias (last element) and horizon/time/rolling lag features for physical readability
    physical = {
        "wind_speed_10m": "low wind" if contribs[2] > 0 else "good wind",
        "boundary_layer_height": "a shallow mixing layer" if contribs[7] > 0 else "deeper air mixing",
        "relative_humidity_2m": "high humidity" if contribs[5] > 0 else "dry air",
        "temperature_2m": "cold-morning air" if contribs[6] > 0 else "warmer air",
        "cams_pm25": "high regional CAMS PM2.5" if contribs[0] > 0 else "lower regional PM2.5",
        "last_obs_pm25": "high recent station readings" if contribs[12] > 0 else "cleaner recent readings",
    }
    idx_map = {name: i for i, name in enumerate(MF.FEATURE_NAMES)}
    ranked = sorted(physical.keys(), key=lambda k: abs(contribs[idx_map[k]]), reverse=True)
    top1, top2 = physical[ranked[0]], physical[ranked[1]]
    return f"{top1.capitalize()} and {top2} are driving the forecast around {hour:02d}:00."


def predict_station_24h(
    cams_series: dict,
    last_obs_pm25: float | None,
    obs_age_hours: float,
    roll_3h: float | None,
    roll_24h: float | None,
) -> list[dict]:
    """Predict 24h [{q10, q50, q90, why, model_used}] for one station."""
    boosters = _load_boosters()
    now_idx = cams_series.get("now", 0)
    times = cams_series.get("time", [])
    out = []
    for h in range(1, PC.MODEL_HORIZONS + 1):
        idx = min(now_idx + h, len(times) - 1) if times else 0
        ts = times[idx] if times else "2026-12-19T06:00"
        hour = int(ts[11:13]) if len(ts) >= 13 else (6 + h) % 24
        def _at(key, default):
            seq = cams_series.get(key)
            return seq[idx] if seq and idx < len(seq) else default

        cams_p25 = _at("pm25", 0.0) or 0.0
        cams_p10 = _at("pm10", cams_p25 * 1.6)
        wind = _at("wind", 2.0)
        blh = _at("blh", 500.0)
        vis = _at("visibility", 5000.0)
        rh = _at("rh", 60.0)
        temp = _at("temp", 15.0)
        wdir = _at("wdir", 0.0)

        if boosters is None:
            # Graceful fallback when model files are not yet trained
            q50 = round(float(cams_p25), 1)
            q10 = round(max(0.0, q50 * 0.75), 1)
            q90 = round(q50 * 1.25, 1)
            why = "Using CAMS regional model (station-corrected ML model not loaded)."
            used = "cams_fallback"
        else:
            row = MF.build_feature_row(
                cams_pm25=cams_p25,
                cams_pm10=cams_p10,
                wind_speed_10m=wind,
                wind_direction_10m=wdir,
                relative_humidity_2m=rh,
                temperature_2m=temp,
                boundary_layer_height=blh,
                visibility=vis,
                hour=hour,
                weekday=5,
                last_obs_pm25=last_obs_pm25,
                obs_age_hours=obs_age_hours + h,
                roll_3h_mean=roll_3h,
                roll_24h_mean=roll_24h,
                horizon=h,
            )
            q10 = round(max(0.0, float(boosters[0.1].predict([row])[0])), 1)
            q50 = round(max(q10, float(boosters[0.5].predict([row])[0])), 1)
            q90 = round(max(q50, float(boosters[0.9].predict([row])[0])), 1)
            contribs = boosters[0.5].predict([row], pred_contrib=True)[0]
            why = explain_contrib(list(contribs), hour)
            used = "lgbm_quantile"

        out.append({
            "horizon": h,
            "time": ts,
            "q10": q10,
            "q50": q50,
            "q90": q90,
            "why": why,
            "model_used": used,
            "visibility": vis,
            "wind": wind,
            "blh": blh,
            "pm10": cams_p10,
            "dust": _at("dust", None),
            "co": _at("co", None),
        })
    return out
