"""Practice window planner: session rules, best 2h slot, fog warning, and headline."""
from __future__ import annotations

from . import practice_config as PC, response


def best_practice_window(hourly: list[dict], session_key: str = "nets", sensitive: bool = False) -> dict:
    """Find best contiguous 2h window between 05:30 and 19:00 local."""
    sess = PC.SESSIONS.get(session_key, PC.SESSIONS["nets"])
    max_pm25 = sess["max_pm25"] * (0.75 if sensitive else 1.0)

    day_slots = [
        h for h in hourly
        if PC.PRACTICE_START_HOUR <= response.hour_of(h["time"]) <= PC.PRACTICE_END_HOUR
    ]
    if len(day_slots) < 2:
        day_slots = hourly[:2]

    best = None
    for i in range(len(day_slots) - 1):
        a, b = day_slots[i], day_slots[i + 1]
        mean_pm25 = round((a["q50"] + b["q50"]) / 2.0, 1)
        if best is None or mean_pm25 < best["mean_pm25"]:
            best = {
                "start": a["time"],
                "end": b["time"],
                "mean_pm25": mean_pm25,
                "q10": round((a["q10"] + b["q10"]) / 2.0, 1),
                "q90": round((a["q90"] + b["q90"]) / 2.0, 1),
                "why": a.get("why", ""),
                "fog_warning": any((x.get("visibility") or 5000) < PC.FOG_VISIBILITY_M for x in (a, b)),
                "cause": response.likely_cause(
                    pm=mean_pm25,
                    pm10=a.get("pm10"),
                    dust=a.get("dust"),
                    co=a.get("co"),
                    wind=a.get("wind"),
                    blh=a.get("blh"),
                    hour=response.hour_of(a["time"]),
                ),
            }

    best["safe"] = best["mean_pm25"] <= max_pm25
    best["action"] = "Outdoor OK" if best["safe"] else "Move indoors"
    best["rule"] = sess["max_aqi_label"] + (" (sensitive players: stricter)" if sensitive else "")
    return best


def plan_grounds(ground_forecasts: list[dict], session_key: str = "nets", sensitive: bool = False) -> dict:
    """Compare 2-4 grounds and pick the overall best practice headline."""
    results = []
    for gf in ground_forecasts:
        win = best_practice_window(gf["hourly"], session_key=session_key, sensitive=sensitive)
        results.append({
            "ground": gf["ground"],
            "confidence": gf["confidence"],
            "confidence_reason": gf["confidence_reason"],
            "stations_used": gf["stations_used"],
            "fallback": gf["fallback"],
            "hourly": gf["hourly"],
            "best_window": win,
        })

    if not results:
        return {"headline": "Add 2-4 grounds to compare practice windows.", "grounds": []}

    best_g = min(results, key=lambda r: r["best_window"]["mean_pm25"])
    bw = best_g["best_window"]
    t_str = f"{bw['start'][11:16]}-{bw['end'][11:16]}"
    headline = (
        f"{best_g['ground']['name']}, {t_str}, PM2.5 ~{bw['mean_pm25']} ug/m3 "
        f"({best_g['confidence'].lower()} confidence) — {bw['action']}"
    )
    return {
        "session": session_key,
        "sensitive": sensitive,
        "headline": headline,
        "best_ground_id": best_g["ground"].get("id"),
        "grounds": results,
    }
