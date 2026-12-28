from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import sign_up
from vitalboard.metrics.registry import all_metrics, by_apple_type, by_hae_name


def test_definitions_are_complete() -> None:
    metrics = all_metrics()
    assert metrics["steps"] is by_apple_type()["StepCount"] is by_hae_name()["step_count"]
    for metric in metrics.values():
        assert metric.explanation.what and metric.explanation.how, metric.id
        assert metric.valid[0] < metric.valid[1], metric.id
        assert (metric.loinc is None) or metric.ucum, f"{metric.id}: LOINC braucht UCUM"
        if metric.explanation.ranges:
            assert metric.explanation.source_url, f"{metric.id}: Bereich ohne Quelle"


def test_foreign_names_are_unique() -> None:
    for field in ("apple", "hae", "loinc"):
        names = [getattr(m, field) for m in all_metrics().values() if getattr(m, field)]
        assert len(names) == len(set(names)), field


def test_every_table_row_has_a_file() -> None:
    doc = Path(__file__).parents[2] / "docs/referenz/messgroessen.md"
    tables = doc.read_text().split("## Erklärungen")[0]
    ids = {line.split("|")[1].strip() for line in tables.splitlines() if line.startswith("| ")}
    assert ids - {"id"} == set(all_metrics())


def test_catalog_needs_a_login(app_client: TestClient) -> None:
    assert app_client.get("/api/metrics").status_code == 401
    sign_up(app_client, "anna")
    steps = next(m for m in app_client.get("/api/metrics").json() if m["id"] == "steps")
    assert (steps["name"], steps["unit"]) == ("Schritte", "Schritte")
    assert steps["explanation"]["what"]
