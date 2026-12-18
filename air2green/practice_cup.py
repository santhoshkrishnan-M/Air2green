"""Winter Cup scheduler (Tier C1): assign matches to grounds/slots minimising total dose."""
from __future__ import annotations

from . import practice_dose as PD


def schedule_matches(matches: list[str], ground_slots: list[dict], session_key: str = "match") -> list[dict]:
    """Greedy assignment of matches to (ground, slot) pairs with lowest PM2.5, no double-booking."""
    ordered = sorted(ground_slots, key=lambda s: s["pm25"])
    used = set()
    plan = []
    for m in matches:
        for s in ordered:
            key = (s["ground_id"], s["start"])
            if key not in used:
                used.add(key)
                plan.append({
                    "match": m,
                    "ground_id": s["ground_id"],
                    "start": s["start"],
                    "pm25": s["pm25"],
                    "dose_ug": PD.session_dose_ug(s["pm25"], session_key),
                })
                break
    return plan
