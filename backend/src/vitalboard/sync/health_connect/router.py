"""Die Schnittstelle von HealthLog Sync, siehe docs/referenz/sync-android.md."""

import hashlib
import logging
import re
import zlib
from datetime import UTC, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import ValidationError
from sqlalchemy import delete, func, select

from vitalboard import __version__
from vitalboard.accounts.deps import ClientIp, Config
from vitalboard.accounts.service import now
from vitalboard.accounts.throttle import Throttle, throttle
from vitalboard.db import Db
from vitalboard.samples.models import SampleRecord
from vitalboard.sync import tokens
from vitalboard.sync.health_connect import mapping, service
from vitalboard.sync.health_connect.errors import HealthConnectError, ok
from vitalboard.sync.health_connect.schemas import Batch, PairRequest
from vitalboard.sync.models import ApiToken, IdempotencyKey

router = APIRouter(tags=["health-connect"], include_in_schema=False)

MAX_BYTES = 4 * 1024 * 1024
MAX_ITEMS = 500
MAX_SAMPLES = 5_000
PER_MINUTE = 60
TOKEN_DAYS = 365
RENEW_DAYS = 30
HISTORY_DAYS = 90
KEY = re.compile(r"^[A-Za-z0-9_\-:.]{8,128}$")
batches = Throttle(window_seconds=60)
log = logging.getLogger("vitalboard.sync")


def _limit(counter: Throttle, key: str, limit: int) -> None:
    try:
        counter.check({key: limit})
    except HTTPException as error:
        raise HealthConnectError(
            429, "http.too_many_requests", "Zu viele Anfragen", dict(error.headers or {})
        ) from error


async def device_token(request: Request, db: Db) -> ApiToken:
    authorization = request.headers.get("authorization", "")
    token = await tokens.find_token(db, authorization)
    if token is not None and token.scope == tokens.HEALTH_CONNECT:
        return token
    if token is not None or not authorization:
        raise HealthConnectError(
            403, "health-connect.device_token_required", "Nur für gekoppelte Geräte"
        )
    raise HealthConnectError(401, "health-connect.device_unpaired", "Bitte neu koppeln")


Device = Annotated[ApiToken, Depends(device_token, scope="function")]


async def _body(request: Request) -> bytes:
    """Begrenzt vor und nach dem Entpacken."""
    too_large = HealthConnectError(413, "health-connect.batch.too_large", "Paket zu groß")
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BYTES:
            raise too_large
    if request.headers.get("content-encoding", "").lower() != "gzip":
        return bytes(raw)
    unpacker = zlib.decompressobj(wbits=31)
    try:
        data = unpacker.decompress(bytes(raw), MAX_BYTES + 1)
    except zlib.error as error:
        raise HealthConnectError(422, "health-connect.batch.invalid", "Kein gzip") from error
    if len(data) > MAX_BYTES or unpacker.unconsumed_tail:
        raise too_large
    return data


@router.get("/version")
async def version() -> dict[str, Any]:
    return ok({"version": __version__, "features": ["health-connect.sync"]})


@router.post("/health-connect/pair")
async def pair(request: Request, db: Db, ip: ClientIp) -> dict[str, Any]:
    limits = {f"pair:{ip}": 20}
    _limit(throttle, f"pair:{ip}", 20)
    try:
        data = PairRequest.model_validate_json(await request.body())
    except ValidationError as error:
        raise HealthConnectError(422, "health-connect.pair.invalid", "Ungültig") from error
    code = await tokens.find_code(db, data.code, tokens.HEALTH_CONNECT)
    if code is None:
        throttle.fail(limits)
        raise HealthConnectError(401, "health-connect.pair.code_invalid", "Der Code ist ungültig")
    previous = await db.scalar(select(ApiToken).where(ApiToken.install_id == data.installId))
    if previous and previous.user_id != code.user_id:
        raise HealthConnectError(
            409, "health-connect.pair.install_taken", "Mit anderem Konto gekoppelt"
        )
    if previous:
        await db.delete(previous)
        await db.flush()
    expires = now() + timedelta(days=TOKEN_DAYS)
    secret, token = await tokens.create_token(
        db,
        code.user_id,
        tokens.HEALTH_CONNECT,
        data.deviceModel,
        install_id=data.installId,
        expires_at=expires,
    )
    await db.delete(code)
    log.info("HealthLog Sync gekoppelt: Gerät %r, App %s", data.deviceModel[:60], data.appVersion)
    return ok(
        {
            "token": secret,
            "tokenExpiresAt": expires.isoformat(),
            "deviceId": str(token.id),
            "server": {"version": __version__},
        }
    )


@router.get("/health-connect/state")
async def state(token: Device, db: Db) -> dict[str, Any]:
    newest: dict[str, datetime] = dict(
        (
            await db.execute(
                select(SampleRecord.metric, func.max(SampleRecord.start_at))
                .where(
                    SampleRecord.user_id == token.user_id,
                    SampleRecord.external_id.startswith("hc:"),
                )
                .group_by(SampleRecord.metric)
            )
        )
        .tuples()
        .all()
    )
    since = datetime.combine(now().date() - timedelta(days=HISTORY_DAYS), time(), UTC).isoformat()
    return ok(
        {
            "serverNow": now().isoformat(),
            "tokenExpiresAt": token.expires_at.isoformat() if token.expires_at else None,
            "wantedTypes": mapping.WANTED_TYPES,
            "wantedAggregates": mapping.WANTED_AGGREGATES,
            "skipPackages": [],
            "rawHeartRateDays": HISTORY_DAYS,
            "rawHeartRateFrom": since,
            "rawDenseFrom": since,
            "historyFrom": None,
            "capabilities": ["record-origin", "record-detail", "gzip", "workout-detail"],
            "storesRoutes": True,
            "types": {
                kind: {"newestAt": at.isoformat() if (at := newest.get(metric)) else None}
                for kind, metric in mapping.METRIC_OF_TYPE.items()
            },
            "limits": {
                "maxItems": MAX_ITEMS,
                "maxSamples": MAX_SAMPLES,
                "maxBytes": MAX_BYTES,
                "batchesPerMinute": PER_MINUTE,
                "backfillWindowDays": 7,
                "maxInFlight": 1,
            },
        }
    )


@router.post("/health-connect/batch")
async def batch(
    request: Request, response: Response, token: Device, db: Db, settings: Config
) -> dict[str, Any]:
    key = request.headers.get("idempotency-key", "")
    if not KEY.match(key):
        raise HealthConnectError(
            400, "health-connect.batch.idempotency_key_required", "Idempotency-Key fehlt"
        )
    _limit(batches, f"batch:{token.id}", PER_MINUTE)
    batches.fail({f"batch:{token.id}": PER_MINUTE})
    body = await _body(request)
    body_hash = hashlib.sha256(body).digest()
    # Sperrt den Schlüssel bis zum Ende: Zwei Pakete desselben Geräts laufen nacheinander.
    await db.execute(select(ApiToken.id).where(ApiToken.id == token.id).with_for_update())
    stored = await db.get(IdempotencyKey, (token.id, key, body_hash))
    if stored:
        response.headers["X-Idempotent-Replay"] = "true"
        return ok(stored.response)

    try:
        data = Batch.model_validate_json(body)
    except ValidationError as error:
        raise HealthConnectError(422, "health-connect.batch.invalid", "Ungültig") from error
    samples = sum(len(s) for r in data.records if isinstance(s := r.get("samples"), list))
    items = len(data.records) + len(data.aggregates) + len(data.deletes)
    if items > MAX_ITEMS or samples > MAX_SAMPLES:
        raise HealthConnectError(422, "health-connect.batch.too_large", "Zu viele Einträge")

    result = await service.apply(db, token.user_id, data, settings.tz)
    if token.expires_at and token.expires_at < now() + timedelta(days=RENEW_DAYS):
        token.expires_at = now() + timedelta(days=TOKEN_DAYS)
    await db.execute(
        delete(IdempotencyKey).where(IdempotencyKey.created_at < now() - timedelta(hours=24))
    )
    log.info("HealthLog Sync: %s Einträge angenommen, %s insgesamt", result["accepted"], items)
    db.add(IdempotencyKey(token_id=token.id, key=key, body_hash=body_hash, response=result))
    return ok(result)
