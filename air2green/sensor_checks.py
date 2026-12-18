"""Sensor quality checks: flatlines, robust-z spikes, and impossible values."""
from __future__ import annotations

import math
import statistics
from typing import Sequence

from . import practice_config as PC


def is_impossible(val: float | None) -> bool:
    if val is None:
        return True
    try:
        f = float(val)
        return math.isnan(f) or math.isinf(f) or f < PC.PM25_MIN or f > PC.PM25_MAX
    except (TypeError, ValueError):
        return True


def is_flatline(values: Sequence[float | None], min_hours: int = PC.FLATLINE_HOURS) -> bool:
    """True if the most recent `min_hours` non-None values are identical."""
    clean = [float(v) for v in values if not is_impossible(v)]
    if len(clean) < min_hours:
        return False
    tail = clean[-min_hours:]
    return max(tail) - min(tail) < 1e-6


def is_spike(values: Sequence[float | None], z_thresh: float = PC.SPIKE_ROBUST_Z) -> bool:
    """True if the latest value has robust z-score > z_thresh over the last 48h."""
    clean = [float(v) for v in values[-PC.SPIKE_WINDOW_HOURS:] if not is_impossible(v)]
    if len(clean) < 6:
        return False
    latest = clean[-1]
    hist = clean[:-1]
    med = statistics.median(hist)
    mad = statistics.median([abs(x - med) for x in hist])
    scale = 1.4826 * mad if mad > 1e-6 else max(1.0, 0.1 * med)
    return abs(latest - med) / scale > z_thresh


def check_series(values: Sequence[float | None]) -> dict:
    """Return {flagged: bool, reason: str | None, clean_values: list[float]}."""
    clean = [float(v) for v in values if not is_impossible(v)]
    if not clean:
        return {"flagged": True, "reason": "no valid readings", "clean_values": []}
    if is_impossible(values[-1] if values else None):
        return {"flagged": True, "reason": "impossible value (<0 or >1000)", "clean_values": clean}
    if is_flatline(values):
        return {"flagged": True, "reason": f"flatline (>={PC.FLATLINE_HOURS}h identical)", "clean_values": clean}
    if is_spike(values):
        return {"flagged": True, "reason": f"spike (robust z > {PC.SPIKE_ROBUST_Z})", "clean_values": clean}
    return {"flagged": False, "reason": None, "clean_values": clean}
