"""Unit tests for shared ML feature engineering and fallback inference."""
from __future__ import annotations

from air2green import forecast_ml as FM, ml_features as MF


def test_feature_vector_length_and_no_nans():
    row = MF.build_feature_row(
        cams_pm25=120.0,
        cams_pm10=None,
        wind_speed_10m=2.5,
        wind_direction_10m=180.0,
        relative_humidity_2m=70.0,
        temperature_2m=12.0,
        boundary_layer_height=250.0,
        visibility=900.0,
        hour=7,
        weekday=5,
        last_obs_pm25=105.0,
        obs_age_hours=1.0,
        roll_3h_mean=108.0,
        roll_24h_mean=115.0,
        horizon=3,
    )
    assert len(row) == len(MF.FEATURE_NAMES)
    assert all(isinstance(x, float) for x in row)


def test_predict_station_24h_runs():
    cams = {"time": [f"2026-12-19T{h:02d}:00" for h in range(24)], "pm25": [80.0] * 24, "now": 0}
    preds = FM.predict_station_24h(cams, 75.0, 1.0, 76.0, 82.0)
    assert len(preds) == 24
    assert all(p["q10"] <= p["q50"] <= p["q90"] for p in preds)
