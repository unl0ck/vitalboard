import json
from typing import Any

from fastapi.testclient import TestClient

from tests.exports import SAMPLE
from tests.helpers import sign_up
from tests.test_imports import daily, job, run_worker, upload


def load(client: TestClient, content: Any) -> dict[str, Any]:
    ident = upload(client, json.dumps(content).encode(), "werte.json")["id"]
    assert run_worker()
    result = job(client, ident)
    return result


def observation(code: str, value: float, unit: str, **extra: Any) -> dict[str, Any]:
    return {
        "resourceType": "Observation",
        "status": "final",
        "code": {"coding": [{"system": "http://loinc.org", "code": code}]},
        "effectiveDateTime": "2026-01-05T07:30:00+01:00",
        "valueQuantity": {"value": value, "code": unit},
        **extra,
    }


def test_round_trip(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    upload(app_client, SAMPLE)
    assert run_worker()
    url = "/api/metrics/body_mass/entries"
    entry = {"at": "2026-01-05T07:30:00+01:00", "value": 81.4}
    assert app_client.post(url, json=entry).status_code == 204
    pressure = {"at": "2026-01-05T07:00:00+01:00", "systolic": 130, "diastolic": 85}
    assert app_client.post("/api/blood-pressure", json=pressure).status_code == 204

    response = app_client.get("/api/export/fhir")
    assert response.headers["content-type"].startswith("application/fhir+json")
    bundle = response.json()
    codes = [e["resource"]["code"]["coding"][0]["code"] for e in bundle["entry"]]
    assert "85354-9" in codes and "8480-6" in codes  # Paar und einzelner Wert
    [panel] = [e for e in bundle["entry"] if "component" in e["resource"]]
    assert [c["valueQuantity"]["value"] for c in panel["resource"]["component"]] == [130, 85]
    later = app_client.get("/api/export/fhir?from=2027-01-01").json()
    assert later["entry"] == []

    original = daily("anna")
    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert load(app_client, bundle)["status"] == "done"
    copy = daily("ben")
    for metric in ("body_mass", "steps", "blood_pressure_systolic", "blood_pressure_diastolic"):
        key = (metric, "2026-01-05")
        assert copy[key] == original[key], metric


def test_import_rules(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    bundle = {
        "resourceType": "Bundle",
        "entry": [
            {"resource": observation("15074-8", 5.0, "mmol/L")},
            {"resource": observation("29463-7", 180, "[lb_av]")},
            {"resource": observation("29463-7", 99, "kg", status="entered-in-error")},
            {"resource": observation("1234-5", 1, "kg")},
            {"resource": observation("93832-4", 7, "h")},
            {"resource": observation("29463-7", 80, "kg", effectiveDateTime="2026-01")},
            {"resource": {"resourceType": "Patient"}},
        ],
    }
    done = load(app_client, bundle)
    assert done["status"] == "done"
    assert done["result"]["skipped_types"] == {"LOINC 1234-5": 1, "Schlafdauer": 1, "Patient": 1}
    assert done["result"]["invalid"] == 1
    values = {metric: value for (metric, _), value in daily("anna").items()}
    assert values == {"blood_glucose": 90.078, "body_mass": 81.647}


def test_single_observation_and_nonsense(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    assert load(app_client, observation("8867-4", 60, "/min"))["status"] == "done"
    assert daily("anna")["heart_rate", "2026-01-05"] == 60
    wrong = load(app_client, {"hallo": 1})
    assert (wrong["status"], "FHIR" in wrong["error"]) == ("failed", True)
    assert app_client.get("/api/export/fhir").status_code == 200
    app_client.cookies.clear()
    assert app_client.get("/api/export/fhir").status_code == 401


def test_profile_codes_keep_the_precise_metric(app_client: TestClient) -> None:
    sign_up(app_client, "anna")
    codings = {"coding": [{"code": "40443-4"}, {"code": "8867-4"}]}
    item = observation("40443-4", 55, "/min") | {"code": codings}
    assert load(app_client, item)["status"] == "done"
    assert list(daily("anna")) == [("resting_heart_rate", "2026-01-05")]
    exported = app_client.get("/api/export/fhir").json()["entry"][0]["resource"]
    assert [c["code"] for c in exported["code"]["coding"]] == ["40443-4", "8867-4"]
