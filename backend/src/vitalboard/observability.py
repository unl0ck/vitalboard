"""Logging und OpenTelemetry.

Grundregel: Methode, Adresse, Status, Dauer, Herkunft und Ablehnungsgrund. Nie Inhalte,
Abfrageparameter, Passwörter, Tokens, Dateinamen oder Gesundheitswerte.
"""

import json
import logging
import sys
import time
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from uuid import uuid4

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from vitalboard import __version__
from vitalboard.config import Settings

log = logging.getLogger("vitalboard.http")
FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
QUIET = ("/assets/", "/icon", "/apple-touch-icon", "/manifest")
MAX_REASON = 4096

# Ohne OTLP-Ziel tut dieser Tracer nichts.
tracer: trace.Tracer = trace.NoOpTracer()


def configure(settings: Settings, service: str) -> Callable[[], None]:
    """Richtet Konsole, Logdatei und OpenTelemetry ein. Liefert das Aufräumen."""
    global tracer
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if settings.log_dir:
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        # Je Dienst eine Datei: Zwei Prozesse dürfen nicht dieselbe rotieren.
        handlers.append(
            RotatingFileHandler(
                settings.log_dir / f"{service}.log", maxBytes=5_000_000, backupCount=5
            )
        )
    logging.basicConfig(level=logging.INFO, format=FORMAT, handlers=handlers, force=True)
    # Der Export selbst soll bei fehlendem Ziel nicht das Log fluten.
    logging.getLogger("opentelemetry").setLevel(logging.CRITICAL)
    if not settings.otel_endpoint:
        return lambda: None

    resource = Resource.create({"service.name": service, "service.version": __version__})
    base = settings.otel_endpoint.rstrip("/")
    traces = TracerProvider(resource=resource)
    traces.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{base}/v1/traces")))
    logs = LoggerProvider(resource=resource)
    logs.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=f"{base}/v1/logs"))
    )
    # Nur unsere eigenen Meldungen gehen hinaus, keine fremden Fehlertexte mit Werten.
    logging.getLogger("vitalboard").addHandler(LoggingHandler(logger_provider=logs))
    tracer = traces.get_tracer("vitalboard")
    log.info("OpenTelemetry an: %s", base)

    def shutdown() -> None:
        traces.shutdown()
        logs.shutdown()

    return shutdown


def reason(body: bytes) -> str:
    """Warum abgelehnt wurde, ohne die abgelehnten Werte."""
    try:
        data = json.loads(body)
        detail = data.get("detail")
        if isinstance(detail, list):
            return "; ".join(
                f"{'.'.join(str(p) for p in item.get('loc', []))}: {item.get('type')}"
                for item in detail[:8]
            )
        code = (data.get("meta") or {}).get("errorCode")
        return " ".join(str(part) for part in (detail or data.get("error"), code) if part)[:300]
    except ValueError, AttributeError, TypeError:
        return ""


class RequestLog:
    """Eine Zeile und ein Span je Anfrage."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method, path = scope["method"], scope["path"]
        request_id = uuid4().hex[:12]
        status = 500
        body = bytearray()
        started = time.perf_counter()

        async def watch(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            elif status >= 400 and len(body) < MAX_REASON:
                body.extend(message.get("body", b"")[:MAX_REASON])
            await send(message)

        # Docker fragt alle paar Sekunden nach dem Zustand.
        if path == "/api/health":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        client = scope["client"][0] if scope.get("client") else "unbekannt"
        agent = headers.get("user-agent", "")[:120]
        with tracer.start_as_current_span(f"{method} {path}", kind=trace.SpanKind.SERVER) as span:
            try:
                await self.app(scope, receive, watch)
            finally:
                duration = (time.perf_counter() - started) * 1000
                why = reason(bytes(body)) if status >= 400 else ""
                if status == 404 and path.startswith("/api/"):
                    why = f"unbekannte Adresse. {why}".strip()
                span.set_attributes(
                    {
                        "http.request.method": method,
                        "url.path": path[:200],
                        "url.scheme": headers.get("x-forwarded-proto", scope.get("scheme", "")),
                        "http.response.status_code": status,
                        "client.address": client,
                        "user_agent.original": agent,
                        "vitalboard.request_id": request_id,
                        "vitalboard.reason": why,
                    }
                )
                if status >= 500:
                    span.set_status(trace.StatusCode.ERROR)
                level = logging.ERROR if status >= 500 else logging.WARNING
                if status < 400:
                    level = logging.DEBUG if path.startswith(QUIET) else logging.INFO
                extra = (
                    f" client={headers['x-client-type'][:20]!r}"
                    if "x-client-type" in headers
                    else ""
                )
                log.log(
                    level,
                    "%s %s %s %.0fms von=%s agent=%r%s%s id=%s",
                    method,
                    # repr verhindert gefälschte Zeilen durch Zeilenumbrüche.
                    repr(path[:200])[1:-1],
                    status,
                    duration,
                    client,
                    agent,
                    extra,
                    f' grund="{why}"' if why else "",
                    request_id,
                )
