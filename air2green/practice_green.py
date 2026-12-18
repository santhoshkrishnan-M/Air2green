"""Cleaner ground, long-term (Tier B5): reuse planting.py for saved grounds."""
from __future__ import annotations

from . import planting


def ground_green_plan(ground: dict, mean24_pm25: float, mixing_height_m: float | None = None, road_dist_m: float | None = 50.0) -> dict:
    site = {
        "name": ground.get("name", "Practice Ground"),
        "type": "college",
        "people": 200,
        "road_dist_m": road_dist_m,
        "green_within_300m": 1,
    }
    gap = planting.green_gap(site, mean24_pm25)
    plan = planting.plan_site(site, "IN")
    te = planting.tree_equivalent(mean24_pm25, mixing_height_m)
    return {
        "ground": ground.get("name"),
        "green_gap": gap,
        "plan": plan,
        "trees_recommended": min(te["tree_equivalent"], te["trees_that_fit"]),
    }
