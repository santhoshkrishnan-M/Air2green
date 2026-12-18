"""All new settings for Clear Air Window (never edit air2green/config.py)."""
from __future__ import annotations

import os

# ---- Default city & OpenAQ v3 -----------------------------------------------
DEFAULT_CITY = {"name": "Delhi", "cc": "IN", "lat": 28.6139, "lon": 77.2090, "tz": "Asia/Kolkata"}
OPENAQ_BASE_URL = "https://api.openaq.org/v3"
OPENAQ_API_KEY = os.getenv("OPENAQ_API_KEY", "")
STATION_RADIUS_KM = 15.0
CITY_SEARCH_RADIUS_KM = 25.0
STALE_STATION_HOURS = 6.0

# ---- Sensor quality checks --------------------------------------------------
FLATLINE_HOURS = 4
SPIKE_WINDOW_HOURS = 48
SPIKE_ROBUST_Z = 5.0
PM25_MIN = 0.0
PM25_MAX = 1000.0

# ---- ML model ---------------------------------------------------------------
MODEL_HORIZONS = 24
QUANTILES = (0.1, 0.5, 0.9)
MODEL_DIR = os.getenv("A2G_MODEL_DIR", os.path.join(os.path.dirname(__file__), "..", "ml", "models"))

# ---- Practice sessions (PM2.5 ug/m3 thresholds; CPCB AQI is 24h-defined) ----
# Stricter for harder breathing: Match <= 100 AQI (~60 ug/m3 PM2.5),
# Drills <= 150 AQI (~75 ug/m3), Nets <= 200 AQI (~90 ug/m3).
SESSIONS = {
    "match": {
        "label": "Full match",
        "max_pm25": 60.0,
        "max_aqi_label": "AQI <= 100 (Satisfactory)",
        "duration_h": 3.0,
        # Estimated minute ventilation for intermittent high-intensity cricket match (~30 L/min = 1.8 m3/h)
        # Source: US EPA Exposure Factors Handbook (2011), Table 6-2 (moderate-to-vigorous activity).
        "breathing_m3_per_h": 1.8,
    },
    "drills": {
        "label": "Fitness drills",
        "max_pm25": 75.0,
        "max_aqi_label": "AQI <= 150 (Moderate)",
        "duration_h": 2.0,
        # Vigorous running/conditioning (~45 L/min = 2.7 m3/h), US EPA Exposure Factors Handbook (2011).
        "breathing_m3_per_h": 2.7,
    },
    "nets": {
        "label": "Nets",
        "max_pm25": 90.0,
        "max_aqi_label": "AQI <= 200 (Moderate-Upper)",
        "duration_h": 2.0,
        # Light-to-moderate skill practice (~20 L/min = 1.2 m3/h), US EPA Exposure Factors Handbook (2011).
        "breathing_m3_per_h": 1.2,
    },
}

PRACTICE_START_HOUR = 5   # 05:30 local (slot 5 or 6 depending on hourly grid)
PRACTICE_END_HOUR = 19    # 19:00 local
FOG_VISIBILITY_M = 1000.0
ROAD_EXPOSURE_M = 60.0

# ---- AWS / DynamoDB ---------------------------------------------------------
PRACTICE_TABLE = os.getenv("A2G_PRACTICE_TABLE", "air2green-practice")
TTL_DAYS = 14
