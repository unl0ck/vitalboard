"""Die Schnittstelle von FreeReps und Health Auto Export, siehe docs/referenz/sync-iphone.md."""

import base64
import hashlib
import logging
import secrets
import zlib
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from sqlalchemy import delete, func, select

from vitalboard import __version__
from vitalboard.accounts.deps import Config
from vitalboard.accounts.service import now
from vitalboard.accounts.throttle import Throttle
from vitalboard.db import Db
from vitalboard.metrics.registry import by_hae_name
from vitalboard.samples.daily import rebuild_daily
from vitalboard.samples.models import SampleRecord
from vitalboard.samples.writer import WriteResult, write_rings, write_samples
from vitalboard.sync import tokens
from vitalboard.sync.freereps.mapping import map_data
from vitalboard.sync.freereps.schemas import Payload, TokenRequest
from vitalboard.sync.models import ApiToken
from vitalboard.workouts.models import Workout
from vitalboard.workouts.writer import write_workouts

router = APIRouter(tags=["freereps"], include_in_schema=False)

MAX_BYTES = 32 * 1024 * 1024
PER_MINUTE = 120
CLIENT_HEADER = "x-freereps-client"
IOS_APP = "freereps-ios"
requests = Throttle(window_seconds=60)
log = logging.getLogger("vitalboard.sync")

# Was FreeReps senden kann, wir aber nicht kennen. Die App liest es dann gar nicht erst.
UNSUPPORTED = """
    distance_swimming apple_move_time apple_stand_time swimming_stroke_count dietary_sugar
    dietary_fiber dietary_fat_saturated dietary_fat_monounsaturated dietary_fat_polyunsaturated
    dietary_cholesterol dietary_sodium dietary_potassium dietary_calcium dietary_iron
    dietary_magnesium dietary_zinc dietary_vitamin_c dietary_vitamin_d running_speed
    running_stride_length running_ground_contact_time running_vertical_oscillation running_power
    physical_effort cycling_speed cycling_power cycling_functional_threshold_power
    cycling_cadence estimated_workout_effort_score workout_effort_score
""".split()  # noqa: SIM905


class SyncError(Exception):
    def __init__(self, status: int, message: str, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.message = message
        self.headers = headers


async def handle(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, SyncError)  # noqa: S101 - nur für die Typprüfung
    return JSONResponse({"error": error.message}, error.status, headers=error.headers)


async def app_token(request: Request, db: Db) -> ApiToken:
    token = await tokens.find_token(db, request.headers.get("authorization", ""))
    if token is None:
        raise SyncError(401, "invalid or missing token")
    if token.scope != tokens.FREEREPS:
        raise SyncError(403, "token has the wrong scope")
    return token


App = Annotated[ApiToken, Depends(app_token, scope="function")]


async def _body(request: Request) -> bytes:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BYTES:
            raise SyncError(413, "payload too large")
    if request.headers.get("content-encoding", "").lower() != "gzip":
        return bytes(raw)
    unpacker = zlib.decompressobj(wbits=31)
    try:
        data = unpacker.decompress(bytes(raw), MAX_BYTES + 1)
    except zlib.error as error:
        raise SyncError(400, "invalid gzip") from error
    if len(data) > MAX_BYTES or unpacker.unconsumed_tail:
        raise SyncError(413, "payload too large")
    return data


@router.get("/api/v1/version")
async def version() -> dict[str, str]:
    return {"server": "vitalboard", "version": __version__}


@router.get("/api/v1/me")
async def me(token: App) -> dict[str, Any]:
    return {
        "login": token.user.username,
        "display_name": token.user.display_name,
        "is_admin": False,
        "auth_method": "token",
        "auth_enabled": True,
    }


@router.get("/api/v1/allowlist")
async def allowlist(token: App) -> list[dict[str, Any]]:
    known = by_hae_name()
    return [{"metric_name": name, "enabled": True} for name in known] + [
        {"metric_name": name, "enabled": False} for name in UNSUPPORTED if name not in known
    ]


@router.get("/api/v1/sync-state")
async def sync_state(request: Request, token: App, db: Db) -> dict[str, Any]:
    """Wo die App weitermachen kann. Nur Daten, die sie selbst geliefert hat."""
    checkpoints: list[dict[str, Any]] = []

    def add(domain: str, item: str, newest: Any, count: int) -> None:
        if count:
            checkpoints.append(
                {
                    "domain": domain,
                    "item": item,
                    "newest_sample": newest.isoformat(),
                    "row_count": count,
                }
            )

    names = {metric.id: name for name, metric in by_hae_name().items()}
    rows = await db.execute(
        select(SampleRecord.metric, func.max(SampleRecord.start_at), func.count())
        .where(SampleRecord.user_id == token.user_id, SampleRecord.external_id.startswith("fr:"))
        .group_by(SampleRecord.metric)
    )
    for metric, newest, count in rows:
        if metric == "sleep":
            add("category_samples", "", newest, count)
        elif metric in names:
            add("metrics", names[metric], newest, count)
    workouts = (
        await db.execute(
            select(func.max(Workout.start_at), func.count()).where(
                Workout.user_id == token.user_id, Workout.external_id.startswith("fr:")
            )
        )
    ).one()
    add("workouts", "", workouts[0], workouts[1])
    return {
        "client": IOS_APP if request.headers.get(CLIENT_HEADER) == IOS_APP else "hae",
        "server_now": now().isoformat(),
        "checkpoints": checkpoints,
    }


async def ingest(request: Request, token: App, db: Db, settings: Config) -> dict[str, Any]:
    key = f"ingest:{token.id}"
    try:
        requests.check({key: PER_MINUTE})
    except HTTPException as error:
        raise SyncError(429, "too many requests", dict(error.headers or {})) from error
    requests.fail({key: PER_MINUTE})
    try:
        payload = Payload.model_validate_json(await _body(request))
    except ValidationError as error:
        raise SyncError(400, "invalid payload") from error
    mapped = map_data(payload.data, ios_app=request.headers.get(CLIENT_HEADER) == IOS_APP)

    written = WriteResult()
    written.merge(await write_samples(db, token.user_id, mapped.samples))
    written.merge(await write_samples(db, token.user_id, mapped.replaced, replace=True))
    workouts = await write_workouts(db, token.user_id, mapped.workouts)
    await write_rings(db, token.user_id, mapped.rings)
    for metric, (first, last) in written.ranges.items():
        await rebuild_daily(db, token.user_id, metric, first, last, settings.tz)

    received = sum(len(m.data) for m in payload.data.metrics)
    added = sum(written.added.values())
    log.info(
        "iPhone-Abgleich: %s Messwerte erhalten, %s neu, %s abgelehnt, %s Trainings neu",
        received,
        added,
        mapped.rejected,
        workouts,
    )
    return {
        "metrics_received": received,
        "metrics_inserted": added,
        "metrics_added": added,
        "metrics_skipped": mapped.skipped,
        "metrics_rejected": mapped.rejected,
        "workouts_received": len(payload.data.workouts),
        "workouts_inserted": workouts,
        "category_samples_inserted": len(payload.data.category_samples),
        "activity_summaries_inserted": len(mapped.rings),
        "message": " ".join(sorted(mapped.messages)) or "ok",
    }


# Beide Schreibweisen: Eine Weiterleitung würde den Schlüssel verlieren.
for path in ("/api/v1/ingest", "/api/v1/ingest/"):
    router.add_api_route(path, ingest, methods=["POST"])


@router.get("/auth/methods")
async def methods() -> dict[str, list[str]]:
    return {"methods": ["password"]}


@router.post("/api/v1/app-login/token")
async def login_token(data: TokenRequest, db: Db) -> dict[str, str]:
    code = await tokens.find_code(db, data.code, tokens.FREEREPS)
    if code is None:
        raise SyncError(400, "unknown or expired code")
    await db.delete(code)
    # Auch bei falschem verifier ist der Code verbraucht.
    await db.commit()
    digest = hashlib.sha256(data.code_verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    if code.challenge is None or not secrets.compare_digest(challenge, code.challenge):
        raise SyncError(400, "code verifier does not match")
    secret, token = await tokens.create_token(
        db, code.user_id, tokens.FREEREPS, f"FreeReps – {code.device_name or 'iPhone'}"
    )
    await db.refresh(token, ["user"])
    if not token.user.is_active:
        raise SyncError(403, "account disabled")
    log.info("FreeReps angemeldet: Konto %r", token.user.username)
    return {"token": secret, "login": token.user.username, "display_name": token.user.display_name}


@router.delete("/api/v1/app-login/token", status_code=204)
async def logout(token: App, db: Db) -> Response:
    await db.execute(delete(ApiToken).where(ApiToken.id == token.id))
    return Response(status_code=204)
