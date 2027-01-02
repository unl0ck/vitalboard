"""Schlüssel und Einmalcodes für Apps. Gespeichert werden nur Hashes."""

import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.accounts.service import hash_token, now
from vitalboard.sync.models import ApiToken, PairingCode

FREEREPS = "freereps"
HEALTH_CONNECT = "health_connect"


async def create_token(
    db: AsyncSession,
    user_id: int,
    scope: str,
    name: str,
    *,
    install_id: str | None = None,
    expires_at: datetime | None = None,
) -> tuple[str, ApiToken]:
    secret = f"vb_{secrets.token_urlsafe(32)}"
    token = ApiToken(
        user_id=user_id,
        scope=scope,
        name=name[:120],
        install_id=install_id,
        token_hash=hash_token(secret),
        expires_at=expires_at,
    )
    db.add(token)
    await db.flush()
    return secret, token


async def find_token(db: AsyncSession, authorization: str) -> ApiToken | None:
    """Liest „Bearer …“. None bei unbekannt, abgelaufen oder gesperrtem Konto."""
    kind, _, secret = authorization.partition(" ")
    if kind.lower() != "bearer" or not secret:
        return None
    token = await db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(secret)))
    if token is None or not token.user.is_active:
        return None
    if token.expires_at and token.expires_at < now():
        return None
    if token.last_used_at is None or token.last_used_at < now() - timedelta(minutes=5):
        token.last_used_at = now()
    return token


async def create_code(
    db: AsyncSession,
    user_id: int,
    scope: str,
    code: str,
    *,
    minutes: int,
    challenge: str | None = None,
    device_name: str = "",
) -> datetime:
    await db.execute(delete(PairingCode).where(PairingCode.expires_at < now()))
    expires = now() + timedelta(minutes=minutes)
    db.add(
        PairingCode(
            code_hash=hash_token(code),
            user_id=user_id,
            scope=scope,
            challenge=challenge,
            device_name=device_name[:120],
            expires_at=expires,
        )
    )
    return expires


async def find_code(db: AsyncSession, code: str, scope: str) -> PairingCode | None:
    found: PairingCode | None = await db.scalar(
        select(PairingCode)
        .where(
            PairingCode.code_hash == hash_token(code),
            PairingCode.scope == scope,
            PairingCode.expires_at > now(),
        )
        .with_for_update()
    )
    return found
