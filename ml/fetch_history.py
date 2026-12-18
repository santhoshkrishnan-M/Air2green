"""Fetch 60-90 days of hourly Delhi station PM2.5 (OpenAQ v3) + CAMS & weather (Open-Meteo).

Usage:
    set OPENAQ_API_KEY=your_key
    python -m ml.fetch_history --days 60
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time

import pandas as pd
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from air2green import config as C  # noqa: E402
from air2green import live, practice_config as PC  # noqa: E402


def _openaq_get(path: str, params: dict, api_key: str) -> dict:
    url = f"{PC.OPENAQ_BASE_URL}{path}"
    r = requests.get(url, params=params, headers={"X-API-Key": api_key}, timeout=30)
    if not r.ok:
        raise RuntimeError(f"OpenAQ {path} -> HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def fetch_delhi_stations(api_key: str, limit: int = 40) -> list[dict]:
    j = _openaq_get(
        "/locations",
        {
            "coordinates": f"{PC.DEFAULT_CITY['lat']},{PC.DEFAULT_CITY['lon']}",
            "radius": int(PC.CITY_SEARCH_RADIUS_KM * 1000),
            "parameters_id": 2,  # PM2.5
            "limit": limit,
        },
        api_key,
    )
    stations = []
    for loc in j.get("results", []):
        coords = loc.get("coordinates") or {}
        pm25_sensors = [s["id"] for s in loc.get("sensors", []) if (s.get("parameter") or {}).get("name") == "pm25"]
        if coords.get("latitude") and coords.get("longitude") and pm25_sensors:
            stations.append({
                "location_id": loc["id"],
                "name": loc.get("name", f"Station {loc['id']}"),
                "lat": coords["latitude"],
                "lon": coords["longitude"],
                "sensor_id": pm25_sensors[0],
            })
    return stations


def fetch_sensor_hourly(sensor_id: int, date_from: str, date_to: str, api_key: str) -> pd.DataFrame:
    rows = []
    page = 1
    while page <= 10:
        j = _openaq_get(
            f"/sensors/{sensor_id}/hours",
            {"date_from": date_from, "date_to": date_to, "limit": 1000, "page": page},
            api_key,
        )
        res = j.get("results", [])
        if not res:
            break
        for item in res:
            ts = (item.get("period") or {}).get("datetimeFrom", {}).get("utc")
            val = item.get("value")
            if ts is not None and val is not None:
                rows.append({"time_utc": ts[:13] + ":00", "pm25_obs": float(val)})
        if len(res) < 1000:
            break
        page += 1
        time.sleep(0.2)
    return pd.DataFrame(rows)


def fetch_open_meteo_history(lat: float, lon: float, past_days: int) -> pd.DataFrame:
    common = {"latitude": lat, "longitude": lon, "timezone": "UTC", "past_days": past_days, "forecast_days": 1}
    aq = live._get(C.AQ_URL, {**common, "hourly": "pm2_5,pm10"})
    wx = live._get(
        C.WX_URL,
        {
            **common,
            "hourly": "wind_speed_10m,wind_direction_10m,relative_humidity_2m,temperature_2m,boundary_layer_height,visibility",
            "wind_speed_unit": "ms",
        },
    )
    aq_h = aq["hourly"]
    wx_h = wx["hourly"]
    df_aq = pd.DataFrame({"time_utc": aq_h["time"], "cams_pm25": aq_h["pm2_5"], "cams_pm10": aq_h["pm10"]})
    df_wx = pd.DataFrame({
        "time_utc": wx_h["time"],
        "wind_speed_10m": wx_h["wind_speed_10m"],
        "wind_direction_10m": wx_h["wind_direction_10m"],
        "relative_humidity_2m": wx_h["relative_humidity_2m"],
        "temperature_2m": wx_h["temperature_2m"],
        "boundary_layer_height": wx_h["boundary_layer_height"],
        "visibility": wx_h["visibility"],
    })
    return pd.merge(df_aq, df_wx, on="time_utc", how="inner")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "data", "delhi_history.parquet"))
    args = parser.parse_args()

    api_key = os.getenv("OPENAQ_API_KEY") or PC.OPENAQ_API_KEY
    if not api_key:
        sys.exit("ERROR: Set OPENAQ_API_KEY in your environment before running fetch_history.py.")

    now = dt.datetime.now(dt.timezone.utc)
    date_to = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    date_from = (now - dt.timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")

    print(f"Fetching Delhi PM2.5 stations within {PC.CITY_SEARCH_RADIUS_KM} km...")
    stations = fetch_delhi_stations(api_key)
    print(f"Found {len(stations)} stations with PM2.5 sensors.")

    all_dfs = []
    for st in stations:
        try:
            obs = fetch_sensor_hourly(st["sensor_id"], date_from, date_to, api_key)
            if len(obs) < 200:
                print(f"  Skip {st['name']} (only {len(obs)} hours)")
                continue
            om = fetch_open_meteo_history(st["lat"], st["lon"], args.days)
            merged = pd.merge(om, obs, on="time_utc", how="left")
            merged["station_id"] = st["location_id"]
            merged["station_name"] = st["name"]
            merged["lat"] = st["lat"]
            merged["lon"] = st["lon"]
            cov = merged["pm25_obs"].notna().mean() * 100
            print(f"  {st['name']}: {len(merged)} rows, obs coverage {cov:.1f}%")
            all_dfs.append(merged)
        except Exception as e:  # noqa: BLE001
            print(f"  Error {st['name']}: {e}")

    if not all_dfs:
        sys.exit("No station data collected.")

    df = pd.concat(all_dfs, ignore_index=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    df.to_parquet(args.out, index=False)
    print(f"\nSaved {len(df)} rows across {df['station_id'].nunique()} stations to {args.out}")
    print(f"Overall obs coverage: {df['pm25_obs'].notna().mean() * 100:.1f}%")


if __name__ == "__main__":
    main()
