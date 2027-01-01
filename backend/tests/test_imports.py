import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD
from tests.db import run_db
from tests.exports import SAMPLE
from tests.helpers import sign_up
from vitalboard.config import get_settings
from vitalboard.db import get_engine, get_sessionmaker
from vitalboard.imports import worker
from vitalboard.imports.parsers import csv


def run_worker() -> bool:
    async def run() -> bool:
        get_engine.cache_clear()
        get_sessionmaker.cache_clear()
        try:
            return await worker.run_next(get_settings())
        finally:
            await get_engine().dispose()
            get_engine.cache_clear()
            get_sessionmaker.cache_clear()

    # Der TestClient hat seine eigene Event-Loop; dort darf sein Pool bleiben.
    return asyncio.run(run())


def upload(client: TestClient, data: bytes, name: str = "export.zip") -> dict[str, object]:
    response = client.put("/api/imports", params={"filename": name}, content=data)
    assert response.status_code == 202, response.text
    result: dict[str, object] = response.json()
    return result


def job(client: TestClient, ident: object) -> dict[str, object]:
    result: dict[str, object] = client.get(f"/api/imports/{ident}").json()
    return result


def daily(username: str) -> dict[tuple[str, str], float]:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession

    async def work(db: AsyncSession) -> dict[tuple[str, str], float]:
        rows = await db.execute(
            text(
                "SELECT metric, day, value FROM daily JOIN users ON users.id = daily.user_id "
                "WHERE username = :name"
            ),
            {"name": username},
        )
        return {(metric, str(day)): round(value, 3) for metric, day, value in rows}

    return run_db(work)


def uploads() -> list[Path]:
    return list(get_settings().upload_dir.glob("*"))


def test_upload_import_and_repeat(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    first = upload(app_client, SAMPLE)
    assert first["status"] == "queued"
    again = app_client.put("/api/imports", params={"filename": "x"}, content=SAMPLE)
    assert again.status_code == 409
    assert run_worker()
    done = job(app_client, first["id"])
    assert (done["status"], done["progress"], done["error"]) == ("done", 100, None)
    result = done["result"]
    assert isinstance(result, dict)
    assert (result["workouts"], result["invalid"]) == (2, 1)
    assert uploads() == []

    values = daily("anna")
    assert values["steps", "2026-01-05"] == 800  # Uhr schlägt Handy
    assert values["sleep", "2026-01-06"] == 3.5
    assert values["activity_rings", "2026-01-05"] == 512

    second = upload(app_client, SAMPLE)
    assert run_worker()
    result = job(app_client, second["id"])["result"]
    assert isinstance(result, dict)
    assert (result["added"], result["workouts"]) == (0, 0)
    assert daily("anna") == values
    assert not run_worker()


def test_a_broken_file_stores_nothing(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    ident = upload(app_client, SAMPLE[:-100])["id"]
    assert run_worker()
    done = job(app_client, ident)
    assert done["status"] == "failed"
    assert "beschädigt" in str(done["error"])
    assert daily("anna") == {}
    assert uploads() == []


def test_unexpected_errors_stay_vague(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("Gewicht 81 kg")

    monkeypatch.setitem(worker.PARSERS, "apple_health", broken)
    sign_up(app_client, "anna")
    ident = upload(app_client, SAMPLE)["id"]
    assert run_worker()
    assert job(app_client, ident)["error"] == worker.UNEXPECTED
    assert uploads() == []


def test_upload_limits(app_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert app_client.put("/api/imports?filename=x", content=b"a").status_code == 401
    sign_up(app_client, "anna")
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert app_client.put("/api/imports?filename=x", content=b"a").status_code == 413
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    chunked = app_client.put("/api/imports?filename=x", content=iter([b"a"]))
    assert chunked.status_code == 411
    assert app_client.put("/api/imports?filename=x", content=b"").status_code == 422
    assert uploads() == []


def test_filename_is_never_a_path(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    ident = upload(app_client, SAMPLE, "../../etc/passwd")["id"]
    assert [p.name for p in uploads()] == [ident]
    assert run_worker()


def test_other_people_see_nothing(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    ident = upload(app_client, SAMPLE)["id"]
    assert run_worker()
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert app_client.get(f"/api/imports/{ident}").status_code == 404
    assert app_client.get("/api/imports").json() == []
    assert app_client.get("/api/export/csv").text.count("\n") == 1


def test_csv_round_trip(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    upload(app_client, SAMPLE)
    assert run_worker()
    exported = app_client.get("/api/export/csv").content
    original = daily("anna")
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    ident = upload(app_client, exported, "vitalboard.csv")["id"]
    assert run_worker()
    assert job(app_client, ident)["status"] == "done"
    # Ringe stehen nicht im CSV.
    assert daily("ben") == {k: v for k, v in original.items() if k[0] != "activity_rings"}


def test_csv_rules(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text(
        "\ufeffmetric;start;value;unit;source\n"
        "body_mass;2026-01-05T07:30:00;81,4;;Waage\n"
        "water;2026-01-05T12:00:00+01:00;0,25;L;'=SUMME\n"
        "body_mass;gestern;80;;\n"
        "gibtsnicht;2026-01-05;1;;\n"
        "activity_rings;2026-01-05;1;;\n",
        encoding="utf-8",
    )
    [batch] = list(csv.parse(path, get_settings(), lambda _: None))
    assert [(s.metric, s.value, s.source_name) for s in batch.samples] == [
        ("body_mass", 81.4, "Waage"),
        ("water", 250, "=SUMME"),
    ]
    assert batch.samples[0].start.utcoffset() is not None
    assert (batch.invalid, batch.invalid_lines) == (3, [4, 5, 6])
    assert csv.protect("=1+1") == "'=1+1"


def test_deleting_health_data(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    upload(app_client, SAMPLE)
    body = {"password": PASSWORD}
    assert app_client.post("/api/me/health-data/delete", json=body).status_code == 409
    assert run_worker()
    wrong = app_client.post("/api/me/health-data/delete", json={"password": "falsch"})
    assert wrong.status_code == 403
    anna = app_client.cookies["session"]
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    upload(app_client, SAMPLE)
    assert run_worker()
    app_client.cookies.clear()
    app_client.cookies.set("session", anna)
    assert app_client.post("/api/me/health-data/delete", json=body).status_code == 204
    assert daily("anna") == {}
    assert daily("ben")
