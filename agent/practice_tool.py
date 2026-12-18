"""Strands agent tool for Clear Air Window: get_practice_plan(grounds, session)."""
from __future__ import annotations

from strands import tool

from air2green import grounds as G, live, practice as P, practice_config as PC


@tool
def get_practice_plan(grounds: list[dict], session: str = "nets") -> dict:
    """Compare 2-4 cricket grounds and return the best 2-hour winter practice window.

    Args:
        grounds: list of {"name": str, "lat": float, "lon": float}
        session: "nets" | "drills" | "match"
    """
    if session not in PC.SESSIONS:
        session = "nets"
    forecasts = []
    for i, g in enumerate(grounds[:4]):
        series = live.city_series(g["lat"], g["lon"])
        # Agent tool uses CAMS fallback if no OpenAQ key is configured
        gf = G.blend_ground_forecast({"id": g.get("id", f"g{i}"), **g}, [], series)
        forecasts.append(gf)
    return P.plan_grounds(forecasts, session_key=session)
