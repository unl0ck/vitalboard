from datetime import date, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.db import TZ, run_db
from tests.exports import SAMPLE
from tests.helpers import sign_up
from tests.test_imports import run_worker, upload
from vitalboard import demo
from vitalboard.accounts.models import User


def today() -> date:
    return datetime.now(TZ).date()


def imported(client: TestClient) -> None:
    sign_up(client, "anna")
    upload(client, SAMPLE)
    assert run_worker()


def series(client: TestClient, metric: str, **params: str) -> dict[str, Any]:
    response = client.get(f"/api/metrics/{metric}/series", params=params)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def test_empty_account(app_client: TestClient) -> None:
    assert app_client.get("/api/overview").status_code == 401
    sign_up(app_client, "anna")
    body = app_client.get("/api/overview").json()
    assert (body["metrics"], body["last_import_at"]) == ([], None)
    assert series(app_client, "steps")["points"] == []
    assert series(app_client, "steps")["summary"] is None


def test_overview_and_series(app_client: TestClient) -> None:
    imported(app_client)
    body = app_client.get("/api/overview").json()
    metrics = {m["id"]: m for m in body["metrics"]}
    assert metrics["steps"]["latest"]["value"] == 800
    assert "caffeine" not in metrics
    assert body["last_import_at"]

    week = series(app_client, "steps", range="week", end="2026-01-07")
    assert [(p["at"], p["value"]) for p in week["points"]] == [("2026-01-05", 800)]
    assert (week["summary"]["kind"], week["previous_end"]) == ("average", "2025-12-31")
    day = series(app_client, "steps", range="day", end="2026-01-05")
    assert [(p["at"], p["value"]) for p in day["points"]] == [("2026-01-05T08:00", 800)]
    assert day["summary"]["kind"] == "total"
    night = series(app_client, "sleep", range="day", end="2026-01-06")
    assert [s["stage"] for s in night["segments"]] == [3, 4, 1]
    assert night["segments"][0]["start"] == "2026-01-05T23:00"
    assert night["summary"]["value"] == 3.5


def test_series_rejects_nonsense(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    future = (today() + timedelta(days=1)).isoformat()
    assert app_client.get(f"/api/metrics/steps/series?end={future}").status_code == 422
    assert app_client.get("/api/metrics/steps/series?range=jahrzehnt").status_code == 422
    assert app_client.get("/api/metrics/gibtsnicht/series").status_code == 404


def test_other_people_see_nothing(app_client: TestClient) -> None:
    imported(app_client)
    workout = app_client.get("/api/workouts").json()[0]
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert app_client.get("/api/overview").json()["metrics"] == []
    assert series(app_client, "steps", end="2026-01-07")["points"] == []
    assert app_client.get("/api/metrics/steps/entries").json() == []
    assert app_client.get("/api/workouts").json() == []
    assert app_client.get(f"/api/workouts/{workout['id']}").status_code == 404
    gone = app_client.delete(
        "/api/metrics/steps/entries", params={"at": "2026-01-05T08:00:00+01:00", "value": 800}
    )
    assert gone.status_code == 404


def test_workouts_can_be_paged(app_client: TestClient) -> None:
    imported(app_client)
    first, second = app_client.get("/api/workouts").json()
    assert (first["sport"], second["sport"]) == ("cycling", "running")
    older = app_client.get("/api/workouts", params={"before": first["start_at"]}).json()
    assert [w["id"] for w in older] == [second["id"]]
    assert app_client.get(f"/api/workouts/{second['id']}").json()["hr_max"] == 172


def test_manual_entries(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    at = f"{today()}T00:01:00"
    url = "/api/metrics/body_mass/entries"
    assert app_client.post(url, json={"at": at, "value": 81.4}).status_code == 204
    [entry] = app_client.get(url).json()
    assert (entry["value"], entry["manual"]) == (81.4, True)
    assert series(app_client, "body_mass")["summary"]["value"] == 81.4
    assert app_client.delete(url, params={"at": entry["start"], "value": 81.4}).status_code == 204
    assert series(app_client, "body_mass")["summary"] is None

    assert app_client.post(url, json={"at": at, "value": 5000}).status_code == 422
    future = f"{today() + timedelta(days=2)}T00:00:00"
    assert app_client.post(url, json={"at": future, "value": 80}).status_code == 422
    steps = app_client.post("/api/metrics/steps/entries", json={"at": at, "value": 5})
    assert steps.status_code == 422


def test_imported_values_cannot_be_deleted(app_client: TestClient) -> None:
    imported(app_client)
    entry = app_client.get("/api/metrics/steps/entries").json()[0]
    response = app_client.delete(
        "/api/metrics/steps/entries", params={"at": entry["start"], "value": entry["value"]}
    )
    assert response.status_code == 404


def test_blood_pressure(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    body = {"at": f"{today()}T00:01:00", "systolic": 80, "diastolic": 120}
    assert app_client.post("/api/blood-pressure", json=body).status_code == 422
    body.update(systolic=121, diastolic=79)
    assert app_client.post("/api/blood-pressure", json=body).status_code == 204
    assert series(app_client, "blood_pressure_diastolic")["summary"]["value"] == 79


def test_demo_data(app_client: TestClient) -> None:
    sign_up(app_client, "anna")

    async def fill(db: AsyncSession) -> None:
        user = await db.scalar(select(User.id))
        assert user is not None
        await demo.fill(db, user, TZ, days=20)

    run_db(fill)
    found = {m["id"] for m in app_client.get("/api/overview").json()["metrics"]}
    everything = {m["id"] for m in app_client.get("/api/metrics").json()}
    assert found == everything
    assert app_client.get("/api/workouts").json()
    try:
        run_db(fill)
    except ValueError:
        pass
    else:
        raise AssertionError("Zweites Füllen muss scheitern")
