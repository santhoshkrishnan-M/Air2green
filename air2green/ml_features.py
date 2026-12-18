"""Shared ML feature engineering for training and inference (no pandas at runtime)."""
from __future__ import annotations

import math
from typing import Sequence

FEATURE_NAMES = [
    "cams_pm25",
    "cams_pm10",
    "wind_speed_10m",
    "wind_dir_sin",
    "wind_dir_cos",
    "relative_humidity_2m",
    "temperature_2m",
    "boundary_layer_height",
    "visibility",
    "hour_sin",
    "hour_cos",
    "weekday",
    "last_obs_pm25",
    "obs_age_hours",
    "roll_3h_mean",
    "roll_24h_mean",
    "horizon",
]


def _safe(val, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        f = float(val)
        return default if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return default


def build_feature_row(
    *,
    cams_pm25: float | None,
    cams_pm10: float | None,
    wind_speed_10m: float | None,
    wind_direction_10m: float | None,
    relative_humidity_2m: float | None,
    temperature_2m: float | None,
    boundary_layer_height: float | None,
    visibility: float | None,
    hour: int,
    weekday: int,
    last_obs_pm25: float | None,
    obs_age_hours: float,
    roll_3h_mean: float | None,
    roll_24h_mean: float | None,
    horizon: int,
) -> list[float]:
    """Build one feature vector in FEATURE_NAMES order."""
    wdir_rad = math.radians(_safe(wind_direction_10m, 0.0))
    hr_rad = 2.0 * math.pi * (hour % 24) / 24.0
    cams_p25 = _safe(cams_pm25, 0.0)
    last_obs = _safe(last_obs_pm25, cams_p25)
    return [
        cams_p25,
        _safe(cams_pm10, cams_p25 * 1.6),
        _safe(wind_speed_10m, 2.0),
        math.sin(wdir_rad),
        math.cos(wdir_rad),
        _safe(relative_humidity_2m, 60.0),
        _safe(temperature_2m, 15.0),
        _safe(boundary_layer_height, 500.0),
        _safe(visibility, 5000.0),
        math.sin(hr_rad),
        math.cos(hr_rad),
        float(weekday % 7),
        last_obs,
        float(max(0.0, obs_age_hours)),
        _safe(roll_3h_mean, last_obs),
        _safe(roll_24h_mean, last_obs),
        float(horizon),
    ]


def rolling_stats(values: Sequence[float | None]) -> tuple[float | None, float | None]:
    """Return (3h_mean, 24h_mean) from recent hourly station values (newest last)."""
    clean = [float(v) for v in values if v is not None and not math.isnan(float(v))]
    if not clean:
        return None, None
    r3 = sum(clean[-3:]) / len(clean[-3:])
    r24 = sum(clean[-24:]) / len(clean[-24:])
    return r3, r24
