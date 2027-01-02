import base64
import hashlib
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD
from tests.exports import SAMPLE
from tests.helpers import sign_up
from tests.test_imports import daily, run_worker, upload

VERIFIER = "v" * 43
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=")
IOS = {"x-freereps-client": "freereps-ios"}


def authorize(client: TestClient) -> str:
    response = client.post(
        "/api/me/apps/authorize",
        json={
            "code_challenge": CHALLENGE.decode(),
            "state": "s1",
            "device_name": "iPhone von Anna",
        },
    )
    assert response.status_code == 200, response.text
    target = urlsplit(response.json()["redirect"])
    assert (target.scheme, parse_qs(target.query)["state"]) == ("freereps", ["s1"])
    return parse_qs(target.query)["code"][0]


def exchange(client: TestClient, code: str, verifier: str = VERIFIER) -> Any:
    return client.post("/api/v1/app-login/token", json={"code": code, "code_verifier": verifier})


def connect(client: TestClient, name: str = "anna") -> dict[str, str]:
    sign_up(client, name)
    return {"authorization": f"Bearer {exchange(client, authorize(client)).json()['token']}", **IOS}


def send(client: TestClient, auth: dict[str, str], **data: Any) -> dict[str, Any]:
    response = client.post("/api/v1/ingest/", json={"data": data}, headers=auth)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def metric(name: str, units: str, **point: Any) -> dict[str, Any]:
    return {"name": name, "units": units, "data": [{"date": "2026-01-05 08:00:00 +0100", **point}]}


def test_login_flow(app_client: TestClient) -> None:
    assert app_client.get("/auth/methods").json() == {"methods": ["password"]}
    assert app_client.get("/api/v1/version").json()["server"] == "vitalboard"
    sign_up(app_client, "anna")
    bad = app_client.post("/api/me/apps/authorize", json={"code_challenge": "kurz", "state": "s"})
    assert bad.status_code == 422

    code = authorize(app_client)
    assert exchange(app_client, code, "falsch").json() == {"error": "code verifier does not match"}
    assert exchange(app_client, code).status_code == 400  # verbraucht

    code = authorize(app_client)
    body = exchange(app_client, code).json()
    assert (body["login"], body["display_name"]) == ("anna", "Anna")
    assert exchange(app_client, code).status_code == 400

    auth = {"authorization": f"Bearer {body['token']}"}
    assert app_client.get("/api/v1/me", headers=auth).json()["login"] == "anna"
    assert app_client.delete("/api/v1/app-login/token", headers=auth).status_code == 204
    assert app_client.get("/api/v1/me", headers=auth).status_code == 401


def test_manual_token_for_health_auto_export(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    wrong = app_client.post("/api/me/apps/token", json={"name": "HAE", "password": "falsch"})
    assert wrong.status_code == 403
    body = app_client.post("/api/me/apps/token", json={"name": "HAE", "password": PASSWORD}).json()
    assert body["url"] == "http://localhost:8000/api/v1/ingest"
    auth = {"authorization": f"Bearer {body['token']}"}
    result = send(
        app_client,
        auth,
        metrics=[
            metric("blood_oxygen_saturation", "%", qty=97),
            {
                "name": "sleep_analysis",
                "units": "hr",
                "data": [{"date": "2026-01-05", "totalSleep": 7}],
            },
        ],
    )
    assert daily("anna")["oxygen_saturation", "2026-01-05"] == 97
    assert "Summarize Data" in result["message"]
    app_client.cookies.clear()
    assert app_client.get("/api/me", headers=auth).status_code == 401


def test_metrics(app_client: TestClient) -> None:
    auth = connect(app_client)
    steps = metric("step_count", "count", qty=800, source_name="Apple Health")
    result = send(
        app_client,
        auth,
        metrics=[
            steps,
            metric("blood_oxygen_saturation", "%", qty=0.97),
            metric("heart_rate", "bpm", Min=58, Avg=64, Max=90),
            metric("blood_pressure", "mmHg", systolic=121, diastolic=79),
            metric("dietary_water", "L", qty=0.25),
            metric("gibtsnicht", "x", qty=1),
            metric("step_count", "count", qty="viele"),
        ],
    )
    assert (result["metrics_skipped"], result["metrics_rejected"]) == (1, 1)
    values = {name: value for (name, _), value in daily("anna").items()}
    assert (values["steps"], values["oxygen_saturation"], values["water"]) == (800, 97, 250)
    assert values["blood_pressure_diastolic"] == 79
    # Eine Stunde wird mit neuem Stand ersetzt, nicht addiert.
    send(app_client, auth, metrics=[metric("step_count", "count", qty=950)])
    assert daily("anna")["steps", "2026-01-05"] == 950


def test_sleep_workouts_and_rings(app_client: TestClient) -> None:
    auth = connect(app_client)
    night = {
        "id": "a1",
        "type": "HKCategoryTypeIdentifierSleepAnalysis",
        "value": 3,
        "start_date": "2026-01-05 01:00:00 +0100",
        "end_date": "2026-01-05 03:00:00 +0100",
        "source": "Apple Watch",
    }
    workout = {
        "id": "w1",
        "name": "Table Tennis",
        "start": "2026-01-05 17:00:00 +0100",
        "end": "2026-01-05 17:30:00 +0100",
        "duration": 1800,
        "distance": {"qty": 5100, "units": "m"},
        "heartRate": {"avg": {"qty": 150, "units": "bpm"}},
        "heartRateData": [{"date": "2026-01-05 17:00:00 +0100", "Avg": 118}],
    }
    rings = {"date": "2026-01-05", "active_energy": 512, "active_energy_goal": 500}
    data = {"category_samples": [night], "workouts": [workout], "activity_summaries": [rings]}
    assert send(app_client, auth, **data)["workouts_inserted"] == 1
    assert send(app_client, auth, **data)["workouts_inserted"] == 0
    assert daily("anna")["sleep", "2026-01-05"] == 2
    assert daily("anna")["activity_rings", "2026-01-05"] == 512
    [stored] = app_client.get("/api/workouts").json()
    assert (stored["sport"], stored["distance_m"]) == ("table_tennis", 5100)


def test_sync_state_counts_only_what_the_app_sent(app_client: TestClient) -> None:
    auth = connect(app_client)
    upload(app_client, SAMPLE)
    assert run_worker()
    assert app_client.get("/api/v1/sync-state", headers=auth).json()["checkpoints"] == []
    send(app_client, auth, metrics=[metric("step_count", "count", qty=5)])
    body = app_client.get("/api/v1/sync-state", headers=auth).json()
    [checkpoint] = body["checkpoints"]
    assert (checkpoint["domain"], checkpoint["item"], checkpoint["row_count"]) == (
        "metrics",
        "step_count",
        1,
    )
    assert body["client"] == "freereps-ios"
    # Export-Einzelwerte und Stundensumme zählen nicht doppelt.
    assert daily("anna")["steps", "2026-01-05"] == 5


def test_access(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    assert app_client.post("/api/v1/ingest", json={"data": {}}).status_code == 401
    allow = connect(app_client, "ben")
    names = app_client.get("/api/v1/allowlist", headers=allow).json()
    enabled = {n["metric_name"]: n["enabled"] for n in names}
    assert enabled["step_count"] and not enabled["running_power"]
    app_client.cookies.clear()
    for path in ("/api/me", "/api/overview"):
        assert app_client.get(path, headers=allow).status_code == 401
    assert app_client.post("/api/v1/ingest", content=b"{", headers=allow).status_code == 400
