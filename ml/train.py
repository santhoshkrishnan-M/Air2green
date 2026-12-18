"""Train LightGBM quantile regression models (q10, q50, q90) using shared ml_features.py.

Usage:
    python -m ml.train
"""
from __future__ import annotations

import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from air2green import ml_features as MF  # noqa: E402
from air2green import practice_config as PC  # noqa: E402


def build_supervised(df: pd.DataFrame, test_days: int = 10):
    df = df.sort_values(["station_id", "time_utc"]).reset_index(drop=True)
    df["dt"] = pd.to_datetime(df["time_utc"])
    cutoff = df["dt"].max() - pd.Timedelta(days=test_days)

    X_train, y_train, X_test, y_test, meta_test = [], [], [], [], []
    for _, grp in df.groupby("station_id"):
        grp = grp.reset_index(drop=True)
        obs = grp["pm25_obs"].to_numpy()
        n = len(grp)
        for i in range(24, n - PC.MODEL_HORIZONS):
            # Find last valid observation at or before i
            last_idx = None
            for k in range(i, max(-1, i - 12), -1):
                if not np.isnan(obs[k]):
                    last_idx = k
                    break
            if last_idx is None:
                continue
            last_obs = float(obs[last_idx])
            age = float(i - last_idx)
            r3, r24 = MF.rolling_stats(obs[max(0, i - 24):i + 1])

            for h in range(1, PC.MODEL_HORIZONS + 1):
                target = obs[i + h]
                if np.isnan(target) or target < PC.PM25_MIN or target > PC.PM25_MAX:
                    continue
                row_t = grp.iloc[i + h]
                dt_t = row_t["dt"]
                feat = MF.build_feature_row(
                    cams_pm25=row_t["cams_pm25"],
                    cams_pm10=row_t["cams_pm10"],
                    wind_speed_10m=row_t["wind_speed_10m"],
                    wind_direction_10m=row_t["wind_direction_10m"],
                    relative_humidity_2m=row_t["relative_humidity_2m"],
                    temperature_2m=row_t["temperature_2m"],
                    boundary_layer_height=row_t["boundary_layer_height"],
                    visibility=row_t["visibility"],
                    hour=dt_t.hour,
                    weekday=dt_t.weekday(),
                    last_obs_pm25=last_obs,
                    obs_age_hours=age + h,
                    roll_3h_mean=r3,
                    roll_24h_mean=r24,
                    horizon=h,
                )
                if grp.iloc[i]["dt"] >= cutoff:
                    X_test.append(feat)
                    y_test.append(float(target))
                    meta_test.append((h, float(row_t["cams_pm25"]), last_obs, str(dt_t)))
                else:
                    X_train.append(feat)
                    y_train.append(float(target))

    return (
        np.array(X_train, dtype=np.float32),
        np.array(y_train, dtype=np.float32),
        np.array(X_test, dtype=np.float32),
        np.array(y_test, dtype=np.float32),
        meta_test,
    )


def main():
    data_path = os.path.join(os.path.dirname(__file__), "data", "delhi_history.parquet")
    if not os.path.exists(data_path):
        sys.exit(f"Missing {data_path}. Run python -m ml.fetch_history first.")

    df = pd.read_parquet(data_path)
    X_train, y_train, X_test, y_test, _ = build_supervised(df)
    print(f"Train rows: {len(X_train)}, Test rows: {len(X_test)}")

    os.makedirs(PC.MODEL_DIR, exist_ok=True)
    for q in PC.QUANTILES:
        tag = int(round(q * 100))
        model = lgb.LGBMRegressor(
            objective="quantile",
            alpha=q,
            n_estimators=300,
            learning_rate=0.05,
            num_leaves=31,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            n_jobs=-1,
        )
        model.fit(
            X_train,
            y_train,
            eval_set=[(X_test, y_test)],
            callbacks=[lgb.early_stopping(30, verbose=False)],
        )
        out_path = os.path.join(PC.MODEL_DIR, f"lgbm_q{tag}.txt")
        model.booster_.save_model(out_path)
        print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
