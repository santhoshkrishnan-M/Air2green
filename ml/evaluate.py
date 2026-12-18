"""Evaluate trained quantile models vs persistence and raw CAMS baselines.

Usage:
    python -m ml.evaluate
"""
from __future__ import annotations

import json
import os
import sys

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from air2green import practice_config as PC  # noqa: E402
from ml.train import build_supervised  # noqa: E402


def mae(y_true, y_pred) -> float:
    return float(np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred))))


def main():
    data_path = os.path.join(os.path.dirname(__file__), "data", "delhi_history.parquet")
    df = pd.read_parquet(data_path)
    _, _, X_test, y_test, meta_test = build_supervised(df)

    q10 = lgb.Booster(model_file=os.path.join(PC.MODEL_DIR, "lgbm_q10.txt")).predict(X_test)
    q50 = lgb.Booster(model_file=os.path.join(PC.MODEL_DIR, "lgbm_q50.txt")).predict(X_test)
    q90 = lgb.Booster(model_file=os.path.join(PC.MODEL_DIR, "lgbm_q90.txt")).predict(X_test)

    horizons = np.array([m[0] for m in meta_test])
    cams = np.array([m[1] for m in meta_test])
    pers = np.array([m[2] for m in meta_test])

    metrics = {
        "test_rows": int(len(y_test)),
        "overall_mae": {
            "ml_q50": round(mae(y_test, q50), 2),
            "raw_cams": round(mae(y_test, cams), 2),
            "persistence": round(mae(y_test, pers), 2),
        },
        "coverage_10_90": round(float(np.mean((y_test >= q10) & (y_test <= q90))), 3),
        "by_horizon": {},
    }
    for label, lo, hi in [("1-6h", 1, 6), ("7-12h", 7, 12), ("13-24h", 13, 24)]:
        mask = (horizons >= lo) & (horizons <= hi)
        metrics["by_horizon"][label] = {
            "ml_q50": round(mae(y_test[mask], q50[mask]), 2),
            "raw_cams": round(mae(y_test[mask], cams[mask]), 2),
            "persistence": round(mae(y_test[mask], pers[mask]), 2),
        }

    metrics_path = os.path.join(os.path.dirname(__file__), "metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(json.dumps(metrics, indent=2))

    # Plot sample 72-hour forecast vs actual
    n_plot = min(72, len(y_test))
    plt.figure(figsize=(10, 4))
    plt.fill_between(range(n_plot), q10[:n_plot], q90[:n_plot], alpha=0.25, label="10-90% range")
    plt.plot(y_test[:n_plot], label="Actual PM2.5", linewidth=1.5)
    plt.plot(q50[:n_plot], label="ML Forecast (q50)", linewidth=1.5)
    plt.plot(cams[:n_plot], "--", label="Raw CAMS", alpha=0.7)
    plt.xlabel("Test sample hours")
    plt.ylabel("PM2.5 (ug/m3)")
    plt.title("Clear Air Window: LightGBM Quantile Forecast vs Actual & Raw CAMS")
    plt.legend()
    plt.tight_layout()
    plot_path = os.path.join(os.path.dirname(__file__), "forecast_vs_actual.png")
    plt.savefig(plot_path, dpi=150)
    print(f"Saved {plot_path}")


if __name__ == "__main__":
    main()
