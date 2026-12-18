"""Unit tests for Clear Air Window core logic (Milestone 3)."""
from __future__ import annotations

from air2green import grounds as G, practice as P, sensor_checks as SC


def _mock_cams_series(base_pm25: float = 110.0):
    times = [f"2026-12-19T{h:02d}:00" for h in range(24)]
    pm25 = [base_pm25 - (35.0 if 6 <= h <= 9 else 0.0) for h in range(24)]
    return {
        "time": times,
        "pm25": pm25,
        "pm10": [v * 1.6 for v in pm25],
        "wind": [1.5 if h < 7 else 3.2 for h in range(24)],
        "blh": [200.0 if h < 7 else 600.0 for h in range(24)],
        "visibility": [600.0 if h == 6 else 4000.0 for h in range(24)],
        "now": 0,
    }


def test_sensor_checks_flatline_spike_impossible():
    assert SC.check_series([42.0, 42.0, 42.0, 42.0])["flagged"] is True
    assert SC.check_series([50.0] * 10 + [600.0])["flagged"] is True
    assert SC.check_series([50.0, -5.0])["flagged"] is True
    assert SC.check_series([50.0, 52.0, 55.0, 53.0])["flagged"] is False


def test_ground_blending_and_fallback():
    cams = _mock_cams_series(110.0)
    st_fresh = {"station_id": 1, "name": "Near", "distance_km": 2.0, "age_hours": 0.5, "history_values": [70.0, 72.0, 68.0, 65.0]}
    res = G.blend_ground_forecast({"id": "g1", "name": "Ground A"}, [st_fresh], cams)
    assert res["fallback"] is False
    assert res["confidence"] == "High"
    assert len(res["hourly"]) == 24

    # No fresh station -> CAMS fallback, Low confidence
    res_fb = G.blend_ground_forecast({"id": "g2", "name": "Ground B"}, [], cams)
    assert res_fb["fallback"] is True
    assert res_fb["confidence"] == "Low"


def test_practice_window_and_fog_warning():
    cams = _mock_cams_series(110.0)
    gf = G.blend_ground_forecast({"id": "g1", "name": "Ground A"}, [], cams)
    plan = P.plan_grounds([gf], session_key="nets")
    assert "Ground A" in plan["headline"]
    bw = plan["grounds"][0]["best_window"]
    assert bw["start"] == "2026-12-19T06:00"
    assert bw["fog_warning"] is True
    assert bw["safe"] is True  # 110 - 35 = 75 <= 90 for nets

    # Stricter for match (<= 60)
    plan_match = P.plan_grounds([gf], session_key="match")
    assert plan_match["grounds"][0]["best_window"]["safe"] is False
    assert plan_match["grounds"][0]["best_window"]["action"] == "Move indoors"


def test_dose_indoor_green_and_cup():
    from air2green import practice_cup as PCup, practice_dose as PD, practice_green as PGr, practice_indoor as PI

    cmp_res = PD.dose_comparison(60.0, 120.0, "nets")
    assert cmp_res["saved_pct"] == 50

    indoor = PI.parse_indoor_elements([{"tags": {"name": "Talkatora Indoor", "leisure": "sports_hall"}, "lat": 28.62, "lon": 77.20}], 28.61, 77.21)
    assert len(indoor) == 1 and indoor[0]["name"] == "Talkatora Indoor"

    gp = PGr.ground_green_plan({"name": "Ground B"}, 95.0, 400.0)
    assert gp["trees_recommended"] > 0

    sched = PCup.schedule_matches(["M1", "M2"], [
        {"ground_id": "g1", "start": "07:00", "pm25": 60.0},
        {"ground_id": "g1", "start": "16:00", "pm25": 120.0},
        {"ground_id": "g2", "start": "07:00", "pm25": 70.0},
    ])
    assert len(sched) == 2
    assert sched[0]["ground_id"] == "g1" and sched[1]["ground_id"] == "g2"
