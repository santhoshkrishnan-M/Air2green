# AIR2GREEN — Clear Air Window Progress

## 1. Existing Architecture Summary
AIR2GREEN is a serverless air-quality monitoring and action platform:
- **Core library (`air2green/`)**:
  - `config.py`: Central configuration, Open-Meteo / Overpass URLs, CPCB & US EPA AQI bands, exposure/tree-equivalent constants, SNS/OpenSearch/local store settings.
  - `live.py`: Live data clients for Open-Meteo Air Quality (CAMS), Open-Meteo Weather, and OpenStreetMap Overpass (schools, hospitals, major roads, parks).
  - `response.py`: `Detect -> Explain -> Act -> Measure` pipeline (`scale_for`, `band`, `alert_level`, `detect_events`, `likely_cause`, `actions_for`, `best_window`, `analyse`, `alert_text`).
  - `planting.py`: `green_gap`, `plan_site`, `tree_equivalent`, `rank_sites` for long-term greening recommendations.
  - `places.py`: Bundled GeoNames city/country lookup (`countries`, `find_country`, `find_city`, `capitals`, `parse_city_list`).
  - `service.py`: High-level `city_report`, `world_report`, `monitor`, `publish` (SNS).
  - `store.py`: Storage abstraction (OpenSearch or local JSON `data/store.json`).
- **Lambdas (`lambdas/handlers.py`)**: API Gateway HTTP API handlers and hourly monitor Lambda, deployed via `template.yaml` (AWS SAM).
- **Agent (`agent/agent.py`)**: Strands Agents SDK with 7 live-data tools (`get_world_air`, `get_country_cities`, etc.), supporting Bedrock, Ollama (`A2G_MODEL_PROVIDER=ollama`), or Anthropic.
- **Web (`web/`)**: Vanilla JS + D3 + TopoJSON (`index.html`, `app.js`, `geo.js`, `styles.css`), light/dark themes, mobile-responsive.
- **Tests (`tests/`)**: `test_backend.py` (using `fakeapi.py` recorded-response pattern) and `browser_check.py` (Playwright).

---

## 2. Existing Functions We Will IMPORT (Read-Only)
| Module | Exact Functions / Symbols Imported | How Used in Clear Air Window |
|---|---|---|
| `air2green.config` | `SCALES`, `CLEAR_HOURS`, `WHO_24H`, `HTTP_TIMEOUT`, `OVERPASS_URLS`, `SNS_TOPIC_ARN` | Shared AQI scales, constants, timeouts, and existing SNS topic ARN |
| `air2green.live` | `_get`, `air_multi`, `city_series`, `merge_series`, `fetch_sites` | CAMS + weather features for ML training/inference, no-station fallback, Overpass road/indoor queries |
| `air2green.response` | `scale_for`, `band`, `alert_level`, `likely_cause`, `best_window`, `hour_of` | CPCB/EPA AQI bands & colours, alert thresholds, "why is it smoggy" rules, base 2h window logic |
| `air2green.planting` | `green_gap`, `plan_site`, `tree_equivalent`, `INDIA_SPECIES`, `GENERIC_SPECIES` | "Cleaner ground, long-term" hedge/tree plan around each saved ground (`practice_green.py`) |
| `air2green.places` | `find_city`, `find_country` | Adding grounds by city/place search |
| `air2green.service` | `publish` | Publishing evening 20:00 IST practice alert to existing SNS topic |
| `tests.fakeapi` | Recorded-response HTTP mocking pattern | Used in `tests/test_practice.py` and `tests/test_ml.py` |

---

## 3. Plan Mapped to Milestones
- **Milestone 1 (Fri night)**: Read repo, run existing tests (`10 passed`), create branch `winter-clear-air-window`, verify Open-Meteo AQ/WX 60-day history & OpenAQ v3 endpoints, write `PROGRESS.md`.
- **Milestone 2 (Fri night / Sat AM)**: Build `ml/fetch_history.py`, `air2green/ml_features.py`, `ml/train.py`, `ml/evaluate.py`. Fetch 60–90 days Delhi station + CAMS + weather data, train LightGBM quantile models (0.1, 0.5, 0.9), evaluate vs. persistence & raw CAMS, save `ml/metrics.json` and forecast-vs-actual PNG.
- **Milestone 3 (Sat AM)**: Implement `air2green/practice_config.py`, `stations.py`, `sensor_checks.py`, `forecast_ml.py`, `grounds.py`, `practice.py`, `agent/practice_tool.py`, plus unit tests in `tests/test_practice.py` and `tests/test_ml.py`.
- **Milestone 4 (Sat PM)**: Build `/practice_lambda` (container image with `numpy`, `lightgbm`, `requests`, `boto3`) and append new DynamoDB table, HttpApi, Lambdas, and schedules to `template.yaml`. Verify locally with `sam local start-api`.
- **Milestone 5 (Sat PM)**: Build `web/practice.js`, `web/practice.css`, `web/practice_i18n.js` (and `practice_heatmap.js`), append nav button + script/link tags to `web/index.html`. Verify with `tests/browser_check_practice.py` (desktop + mobile, light + dark).
- **Milestone 6 (Sat night)**: Deploy with `sam build && sam deploy`, set up Amplify Hosting for `web/`, verify live ingest + 20:00 IST SNS alert, document AWS Budgets alerts ($1, $5) and Free Tier alerts.
- **Milestone 7 (Sun morning)**: Implement Tier A (`practice_dose.py`, sensitive players toggle, `practice_indoor.py`, `.ics` export, shareable URL/WhatsApp) and Tier B (`practice_heatmap.js`, 3-day outlook, model health monitor, better-station hint, `practice_green.py`) with tests.
- **Milestone 8 (Sun)**: Append README section ("Built during the AWS Winter Hackathon"), Mermaid architecture diagram, ML metrics table, screenshots, free-tier & `sam delete` teardown notes, and <3 min demo script.

---

## 4. Risks & Mitigations
1. **OpenAQ v3 API key & Delhi station coverage**: `OPENAQ_API_KEY` is not yet set in the environment. Need user to provide/set it before running `ml/fetch_history.py`. If a station has sparse history, filter to stations with >=70% hourly coverage.
2. **LightGBM in AWS Lambda**: Zip deployments can lack `libgomp`. Mitigated by using a container image in `/practice_lambda` with `numpy`, `lightgbm`, `requests`, `boto3` (no `pandas` at runtime).
3. **Additive-only discipline**: Strictly verify `git diff --stat master` at the end of every milestone to ensure only the 5 allowed existing files are touched (additions only).

---

## 5. Milestone Log
### Milestone 1 — Completed (Fri 18 Dec)
- Branch `winter-clear-air-window` created from `master`.
- Existing tests: `python -m pytest -q` -> **10 passed in 1.89s**.
- Open-Meteo AQ & WX 60-day history for Delhi (`28.6139, 77.2090`): **HTTP 200, 1464 hours** each.
- OpenAQ v3 `/v3/locations`: **HTTP 401** without `X-API-Key` (expected; waiting on `OPENAQ_API_KEY` to verify Delhi station coverage).
