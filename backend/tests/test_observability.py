import logging

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tests.helpers import sign_up
from vitalboard import observability


def lines(caplog: pytest.LogCaptureFixture) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)


def test_foreign_app_is_visible(app_client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="vitalboard")
    response = app_client.post(
        "/api/auth/login",
        json={"email": "a@example.com", "password": "streng-geheim"},
        headers={"user-agent": "HealthLog-iOS/1.7", "x-client-type": "native"},
    )
    assert response.headers["x-request-id"]
    app_client.get("/api/gibt/es/nicht?token=geheim")
    text = lines(caplog)
    assert "POST /api/auth/login 422" in text
    assert "HealthLog-iOS/1.7" in text and "client='native'" in text
    assert "body.username: missing" in text
    assert "GET /api/gibt/es/nicht 404" in text and "unbekannte Adresse" in text
    assert "streng-geheim" not in text and "a@example.com" not in text and "token=" not in text


def test_failed_login_names_the_account(
    app_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    sign_up(app_client, "anna")
    caplog.set_level(logging.INFO, logger="vitalboard")
    app_client.post("/api/auth/login", json={"username": "anna", "password": "falsch-falsch"})
    text = lines(caplog)
    assert "Konto 'anna' (Passwort falsch)" in text
    assert "falsch-falsch" not in text


def test_spans(app_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(observability, "tracer", provider.get_tracer("test"))
    app_client.get("/api/me?geheim=1")
    app_client.get("/api/health")
    [span] = exporter.get_finished_spans()
    assert span.name == "GET /api/me"
    assert span.attributes is not None
    assert span.attributes["http.response.status_code"] == 401
    assert "geheim" not in str(dict(span.attributes))
