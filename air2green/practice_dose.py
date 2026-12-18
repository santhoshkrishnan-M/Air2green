"""Session smog dose meter (Tier A1): dose (ug) = PM2.5 * breathing_rate * duration."""
from __future__ import annotations

from . import practice_config as PC


def session_dose_ug(pm25: float, session_key: str = "nets") -> float:
    sess = PC.SESSIONS.get(session_key, PC.SESSIONS["nets"])
    return round(max(0.0, pm25) * sess["breathing_m3_per_h"] * sess["duration_h"], 1)


def dose_comparison(best_pm25: float, worst_pm25: float, session_key: str = "nets") -> dict:
    d_best = session_dose_ug(best_pm25, session_key)
    d_worst = session_dose_ug(worst_pm25, session_key)
    pct = round(((d_worst - d_best) / d_worst) * 100.0) if d_worst > 0 else 0
    return {
        "best_dose_ug": d_best,
        "worst_dose_ug": d_worst,
        "saved_pct": max(0, pct),
        "summary": f"Practising at the best slot cuts your team's smog dose by {max(0, pct)}%.",
    }
