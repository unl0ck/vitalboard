"""HealthLog Sync aus Sicht der App: dieselben Anfragen, dieselben Erwartungen."""

import gzip
import json
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD
from tests.helpers import sign_up
from tests.test_imports import daily

INSTALL = "test-installation-0001"


def pairing_code(client: TestClient) -> str:
    response = client.post("/api/me/apps/pairing", json={"password": PASSWORD})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["link"] == (
        f"healthlog-sync://pair?server=http%3A%2F%2Flocalhost%3A8000&code={body['code']}"
    )
    code: str = body["code"]
    return code


def pair(client: TestClient, code: str, install: str = INSTALL) -> Any:
    return client.post(
        "/api/health-connect/pair",
        json={"code": code, "installId": install, "deviceModel": "Pixel", "appVersion": "1.0"},
    )


def connect(client: TestClient, name: str = "anna") -> dict[str, str]:
    sign_up(client, name)
    response = pair(client, pairing_code(client), f"{name}-installation-0001")
    assert response.status_code == 200, response.text
    return {"authorization": f"Bearer {response.json()['data']['token']}"}


def send(client: TestClient, auth: dict[str, str], **batch: Any) -> list[tuple[str, int, str]]:
    response = client.post(
        "/api/health-connect/batch",
        json={"phase": "live", **batch},
        headers={**auth, "idempotency-key": uuid4().hex},
    )
    assert response.status_code == 200, response.text
    assert response.json()["error"] is None
    return [(r["kind"], r["index"], r["status"]) for r in response.json()["data"]["results"]]


def record(kind: str, ident: int = 1, **extra: Any) -> dict[str, Any]:
    return {"id": f"6b1f0c3e-0000-4000-8000-{ident:012d}", "type": kind, **extra}


def weight(grams: float, ident: int = 1) -> dict[str, Any]:
    return record("WeightRecord", ident, time="2026-01-05T06:12:00Z", fields={"weight": grams})


def test_version_and_pairing(app_client: TestClient) -> None:
    version = app_client.get("/api/version").json()
    assert "health-connect.sync" in version["data"]["features"]
    sign_up(app_client, "anna")
    code = pairing_code(app_client)
    app_client.cookies.clear()
    first = pair(app_client, code)
    assert set(first.json()["data"]) == {"token", "tokenExpiresAt", "deviceId", "server"}
    used = pair(app_client, code)
    assert (used.status_code, used.json()["meta"]["errorCode"]) == (
        401,
        "health-connect.pair.code_invalid",
    )
    assert used.json()["data"] is None and used.json()["error"]
    bad = app_client.post("/api/health-connect/pair", json={"code": "x"})
    assert bad.json()["meta"]["errorCode"] == "health-connect.pair.invalid"


def test_install_id_of_another_account(app_client: TestClient) -> None:
    connect(app_client, "anna")
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    code = pairing_code(app_client)
    taken = pair(app_client, code, "anna-installation-0001")
    assert taken.status_code == 409
    assert taken.json()["meta"]["errorCode"] == "health-connect.pair.install_taken"
    # Der Code bleibt gültig, die App nimmt eine neue Kennung.
    assert pair(app_client, code, "ben-installation-0001").status_code == 200


def test_token_only_writes(app_client: TestClient) -> None:
    auth = connect(app_client)
    app_client.cookies.clear()
    for path in ("/api/me", "/api/overview", "/api/export/csv", "/api/admin/users"):
        assert app_client.get(path, headers=auth).status_code == 401, path
    assert app_client.get("/api/health-connect/state", headers=auth).status_code == 200
    nothing = app_client.get("/api/health-connect/state")
    assert nothing.status_code == 403
    wrong = app_client.get("/api/health-connect/state", headers={"authorization": "Bearer x"})
    assert wrong.json()["meta"]["errorCode"] == "health-connect.device_unpaired"


def test_removed_device_has_to_pair_again(app_client: TestClient) -> None:
    auth = connect(app_client)
    [device] = app_client.get("/api/me/apps").json()
    assert (device["name"], device["scope"]) == ("Pixel", "health_connect")
    assert app_client.delete(f"/api/me/apps/{device['id']}").status_code == 204
    assert app_client.get("/api/health-connect/state", headers=auth).status_code == 401


def test_state(app_client: TestClient) -> None:
    auth = connect(app_client)
    send(app_client, auth, records=[weight(81250)])
    data = app_client.get("/api/health-connect/state", headers=auth).json()["data"]
    assert "ExerciseSessionRecord" in data["wantedTypes"]
    assert "HEART_RATE_BPM" in data["wantedAggregates"]
    assert data["types"]["WeightRecord"]["newestAt"].startswith("2026-01-05T06:12")
    assert data["limits"]["maxItems"] == 500


def test_records_update_and_delete(app_client: TestClient) -> None:
    auth = connect(app_client)
    assert send(app_client, auth, records=[weight(81250)]) == [("record", 0, "inserted")]
    assert send(app_client, auth, records=[weight(81250)]) == [("record", 0, "unchanged")]
    assert send(app_client, auth, records=[weight(80000)]) == [("record", 0, "updated")]
    assert daily("anna")["body_mass", "2026-01-05"] == 80
    ident = weight(0)["id"]
    assert send(app_client, auth, deletes=[ident.upper(), record("x", 9)["id"]]) == [
        ("delete", 0, "deleted"),
        ("delete", 1, "not_found"),
    ]
    assert daily("anna") == {}


def test_one_result_per_item(app_client: TestClient) -> None:
    auth = connect(app_client)
    results = send(
        app_client,
        auth,
        records=[
            weight(81250),
            record("CervicalMucusRecord", 2, time="2026-01-05T06:00:00Z"),
            record("WeightRecord", 3, time="gestern", fields={}),
            weight(9_000_000, 4),
        ],
        aggregates=[{"metric": "SCREEN_TIME_DAY", "day": "2026-01-05"}],
    )
    assert [status for _, _, status in results] == [
        "inserted",
        "skipped",
        "rejected",
        "rejected",
        "skipped",
    ]
    assert [index for _, index, _ in results] == [0, 1, 2, 3, 0]


def test_all_record_types(app_client: TestClient) -> None:
    auth = connect(app_client)
    at = {"time": "2026-01-05T06:00:00Z"}
    span = {"start": "2026-01-05T11:00:00Z", "end": "2026-01-05T11:10:00Z"}
    records = [
        record("BodyFatRecord", 1, **at, fields={"percentage": 19}),
        record("LeanBodyMassRecord", 2, **at, fields={"mass": 60000}),
        record("BloodPressureRecord", 3, **at, fields={"systolic": 121, "diastolic": 79}),
        record("RestingHeartRateRecord", 4, **at, fields={"beats_per_minute": 55}),
        record(
            "HeartRateVariabilityRmssdRecord", 5, **at,
            fields={"heart_rate_variability_millis": 40},
        ),
        record("OxygenSaturationRecord", 6, **at, fields={"percentage": 97}),
        record("RespiratoryRateRecord", 7, **at, fields={"rate": 14}),
        record("BloodGlucoseRecord", 8, **at, fields={"level": 5.0}),
        record("BodyTemperatureRecord", 9, **at, fields={"temperature": 36.6}),
        record("Vo2MaxRecord", 10, **at, fields={"vo2_milliliters_per_minute_kilogram": 42}),
        record("HeightRecord", 11, **at, height=1.8),
        record(
            "SleepSessionRecord", 12,
            start="2026-01-04T22:00:00Z", end="2026-01-05T05:00:00Z",
            stages=[{"start": "2026-01-04T22:00:00Z", "end": "2026-01-05T04:00:00Z", "stage": 4}],
        ),
        record("MindfulnessSessionRecord", 13, **span),
        record("NutritionRecord", 14, **span, fields={"energy": 500000, "caffeine": 0.08}),
        record(
            "ExerciseSessionRecord", 15, **span, exerciseType=56, title="Lauf",
            totals={"distanceM": 2000, "heartRateAvg": 150},
            samples=[{"time": "2026-01-05T11:00:00Z", "bpm": 120}],
            route=[{"time": "2026-01-05T11:00:00Z", "lat": 0.0, "lon": 0.0}],
        ),
    ]  # fmt: skip
    assert {s for _, _, s in send(app_client, auth, records=records)} == {"inserted"}
    assert {s for _, _, s in send(app_client, auth, records=records)} == {"unchanged"}
    values = {metric: value for (metric, _), value in daily("anna").items()}
    assert values["height"] == 180
    assert values["blood_glucose"] == 90.078
    assert values["sleep"] == 6
    assert values["mindful_minutes"] == 10
    assert values["dietary_energy"] == 500
    assert values["caffeine"] == 80
    [workout] = app_client.get("/api/workouts").json()
    assert (workout["sport"], workout["distance_m"], workout["title"]) == ("running", 2000, "Lauf")
    changed = records[-1] | {"totals": {"distanceM": 2500}}
    assert send(app_client, auth, records=[changed]) == [("record", 0, "updated")]


def test_heart_rate_in_parts(app_client: TestClient) -> None:
    auth = connect(app_client)
    span = {"start": "2026-01-05T08:00:00Z", "end": "2026-01-05T09:00:00Z"}

    def part(*samples: tuple[int, int]) -> dict[str, Any]:
        return record(
            "HeartRateRecord",
            **span,
            samples=[{"time": f"2026-01-05T08:{m:02d}:00Z", "bpm": b} for m, b in samples],
        )

    send(app_client, auth, records=[part((0, 60), (1, 62))])
    assert send(app_client, auth, records=[part((2, 70))]) == [("record", 0, "inserted")]
    assert daily("anna")["heart_rate", "2026-01-05"] == 64


def test_day_totals(app_client: TestClient) -> None:
    auth = connect(app_client)

    def total(metric: str, value: float, computed: str) -> dict[str, Any]:
        return {"metric": metric, "day": "2026-01-04", "value": value, "computedAt": computed}

    first = total("STEPS_COUNT_TOTAL", 9000, "2026-01-05T06:00:00Z")
    assert send(app_client, auth, aggregates=[first]) == [("aggregate", 0, "inserted")]
    assert send(app_client, auth, aggregates=[first]) == [("aggregate", 0, "unchanged")]
    later = total("STEPS_COUNT_TOTAL", 9500, "2026-01-05T08:00:00Z")
    assert send(app_client, auth, aggregates=[later]) == [("aggregate", 0, "updated")]
    assert send(app_client, auth, aggregates=[first]) == [("aggregate", 0, "skipped")]
    assert daily("anna")["steps", "2026-01-04"] == 9500

    water = total("HYDRATION_VOLUME_TOTAL", 1.75, "2026-01-05T06:00:00Z")
    energy = total("ACTIVE_CALORIES_TOTAL", 450000, "2026-01-05T06:00:00Z")
    send(app_client, auth, aggregates=[water, energy])
    assert daily("anna")["water", "2026-01-04"] == 1750
    assert daily("anna")["active_energy", "2026-01-04"] == 450
    gone = total("HYDRATION_VOLUME_TOTAL", 0, "2026-01-05T09:00:00Z")
    assert send(app_client, auth, aggregates=[gone]) == [("aggregate", 0, "deleted")]
    assert ("water", "2026-01-04") not in daily("anna")


def test_hourly_values(app_client: TestClient) -> None:
    auth = connect(app_client)
    hour = {
        "metric": "HEART_RATE_BPM", "hour": "2025-03-01T07", "zoneOffsetSeconds": 3600,
        "avg": 64, "min": 51, "max": 92,
    }  # fmt: skip
    assert send(app_client, auth, aggregates=[hour]) == [("aggregate", 0, "inserted")]
    assert send(app_client, auth, aggregates=[hour]) == [("aggregate", 0, "unchanged")]
    send(app_client, auth, aggregates=[hour | {"avg": 66}])
    assert daily("anna") == {("heart_rate", "2025-03-01"): 66}


def test_idempotency_gzip_and_limits(app_client: TestClient) -> None:
    auth = connect(app_client)
    url = "/api/health-connect/batch"
    body = json.dumps({"phase": "backfill", "records": [weight(81250)]}).encode()
    headers = {**auth, "idempotency-key": "schluessel-1", "content-encoding": "gzip"}
    first = app_client.post(url, content=gzip.compress(body), headers=headers)
    again = app_client.post(url, content=gzip.compress(body), headers=headers)
    assert first.json() == again.json()
    assert again.headers["x-idempotent-replay"] == "true"

    missing = app_client.post(url, content=body, headers=auth)
    assert missing.json()["meta"]["errorCode"] == "health-connect.batch.idempotency_key_required"
    bomb = app_client.post(url, content=gzip.compress(b" " * 5_000_000), headers=headers)
    assert bomb.status_code == 413
    key = {**auth, "idempotency-key": "schluessel-2"}
    many = app_client.post(url, json={"phase": "live", "deletes": ["a"] * 501}, headers=key)
    assert many.json()["meta"]["errorCode"] == "health-connect.batch.too_large"
    broken = app_client.post(url, content=b"{", headers=key)
    assert broken.json()["meta"]["errorCode"] == "health-connect.batch.invalid"


def test_people_do_not_see_each_other(app_client: TestClient) -> None:
    anna = connect(app_client, "anna")
    send(app_client, anna, records=[weight(81250)])
    [device] = app_client.get("/api/me/apps").json()
    app_client.cookies.clear()
    ben = connect(app_client, "ben")
    ids = [d["id"] for d in app_client.get("/api/me/apps").json()]
    assert device["id"] not in ids
    app_client.delete(f"/api/me/apps/{device['id']}")
    assert send(app_client, ben, deletes=[weight(0)["id"]]) == [("delete", 0, "not_found")]
    assert app_client.get("/api/health-connect/state", headers=anna).status_code == 200
    assert daily("anna")["body_mass", "2026-01-05"] == 81.25
