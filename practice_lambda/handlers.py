"""AWS Lambda handlers for Clear Air Window (API, hourly ingest, 20:00 IST alert)."""
from __future__ import annotations

import datetime as dt
import json
import os
import time
import uuid

import boto3

from air2green import grounds as G, live, practice as P, practice_config as PC, service, stations as ST

_DDB = None


def _table():
    global _DDB
    if _DDB is None:
        _DDB = boto3.resource("dynamodb").Table(PC.PRACTICE_TABLE)
    return _DDB


def _resp(status: int, body: dict | list) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
        },
        "body": json.dumps(body, default=str),
    }


def _ttl(days: int = PC.TTL_DAYS) -> int:
    return int(time.time()) + days * 86400


def api_handler(event, context):
    rc = event.get("requestContext", {}).get("http", {})
    method = rc.get("method", "GET")
    path = rc.get("path", "/")
    qs = event.get("queryStringParameters") or {}

    try:
        if path.endswith("/stations") and method == "GET":
            lat = float(qs.get("lat", PC.DEFAULT_CITY["lat"]))
            lon = float(qs.get("lon", PC.DEFAULT_CITY["lon"]))
            km = float(qs.get("km", PC.STATION_RADIUS_KM))
            return _resp(200, {"stations": ST.nearby_stations(lat, lon, radius_km=km)})

        if path.endswith("/grounds") and method == "GET":
            res = _table().query(
                KeyConditionExpression="PK = :pk",
                ExpressionAttributeValues={":pk": "GROUND"},
            )
            return _resp(200, {"grounds": res.get("Items", [])})

        if path.endswith("/grounds") and method == "POST":
            body = json.loads(event.get("body") or "{}")
            gid = body.get("id") or f"g-{uuid.uuid4().hex[:8]}"
            item = {
                "PK": "GROUND",
                "SK": gid,
                "id": gid,
                "name": body["name"],
                "lat": float(body["lat"]),
                "lon": float(body["lon"]),
                "ttl": _ttl(90),
            }
            _table().put_item(Item=item)
            return _resp(201, item)

        if path.endswith("/grounds") and method == "DELETE":
            gid = qs.get("id")
            if not gid:
                return _resp(400, {"error": "id required"})
            _table().delete_item(Key={"PK": "GROUND", "SK": gid})
            return _resp(200, {"deleted": gid})

        if path.endswith("/practice") and method == "GET":
            session = qs.get("session", "nets")
            sensitive = qs.get("sensitive", "false").lower() == "true"
            gids = [g for g in (qs.get("grounds") or "").split(",") if g]
            saved = _table().query(
                KeyConditionExpression="PK = :pk",
                ExpressionAttributeValues={":pk": "GROUND"},
            ).get("Items", [])
            chosen = [g for g in saved if not gids or g["id"] in gids][:4]
            forecasts = []
            for g in chosen:
                series = live.city_series(float(g["lat"]), float(g["lon"]))
                forecasts.append(G.blend_ground_forecast(g, [], series))
            return _resp(200, P.plan_grounds(forecasts, session_key=session, sensitive=sensitive))

        if path.endswith("/accuracy") and method == "GET":
            res = _table().query(
                KeyConditionExpression="PK = :pk",
                ExpressionAttributeValues={":pk": "METRIC"},
                ScanIndexForward=False,
                Limit=14,
            )
            return _resp(200, {"metrics": res.get("Items", [])})

        if path.endswith("/heatmap") and method == "GET":
            gid = qs.get("ground", "")
            res = _table().query(
                KeyConditionExpression="PK = :pk",
                ExpressionAttributeValues={":pk": f"FORECAST#{gid}"},
                ScanIndexForward=False,
                Limit=14,
            )
            return _resp(200, {"ground": gid, "days": res.get("Items", [])})

        return _resp(404, {"error": f"Unknown route {method} {path}"})
    except Exception as e:  # noqa: BLE001
        return _resp(500, {"error": str(e)})


def ingest_handler(event, context):
    """Hourly job: fetch saved grounds, compute forecasts, store in DynamoDB."""
    saved = _table().query(
        KeyConditionExpression="PK = :pk",
        ExpressionAttributeValues={":pk": "GROUND"},
    ).get("Items", [])
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for g in saved:
        series = live.city_series(float(g["lat"]), float(g["lon"]))
        gf = G.blend_ground_forecast(g, [], series)
        _table().put_item(Item={
            "PK": f"FORECAST#{g['id']}",
            "SK": now,
            "ground_id": g["id"],
            "confidence": gf["confidence"],
            "hourly": gf["hourly"][:24],
            "ttl": _ttl(),
        })
    return {"ingested_grounds": len(saved), "at": now}


def evening_alert_handler(event, context):
    """20:00 IST daily schedule: publish tomorrow's best practice slot to existing SNS topic."""
    saved = _table().query(
        KeyConditionExpression="PK = :pk",
        ExpressionAttributeValues={":pk": "GROUND"},
    ).get("Items", [])
    if not saved:
        return {"skipped": "no saved grounds"}
    forecasts = []
    for g in saved[:4]:
        series = live.city_series(float(g["lat"]), float(g["lon"]))
        forecasts.append(G.blend_ground_forecast(g, [], series))
    plan = P.plan_grounds(forecasts, session_key="nets")
    msg = f"Tomorrow's best practice slot: {plan['headline']}"
    service.publish("AIR2GREEN Clear Air Window", msg)
    return {"published": msg}
