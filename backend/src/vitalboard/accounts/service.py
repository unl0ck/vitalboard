import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta

from anyio import to_thread
from fastapi import HTTPException
from pwdlib import PasswordHash
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.accounts.models import Invite, LoginSession, User
from vitalboard.accounts.throttle import throttle
from vitalboard.config import Settings

log = logging.getLogger("vitalboard.auth")
hasher = PasswordHash.recommended()  # Argon2id
# Wird bei unbekannten Namen geprüft, damit die Antwortzeit nichts verrät.
_DUMMY_HASH = hasher.hash(secrets.token_urlsafe())


def now() -> datetime:
    return datetime.now(UTC)


def hash_token(token: str) -> bytes:
    # Die Tokens sind zufällig und 256 Bit lang, ein schneller Hash genügt.
    return hashlib.sha256(token.encode()).digest()


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(hasher.hash, password)


async def verify_login(db: AsyncSession, username: str, password: str, ip: str) -> User:
    username = username.strip().lower()
    pair = f"login:{ip}:{username}"
    limits = {pair: 5, f"ip:{ip}": 30, f"user:{username}": 50}
    throttle.check(limits)
    user = await db.scalar(select(User).where(User.username == username))
    valid, new_hash = await to_thread.run_sync(
        hasher.verify_and_update, password, user.password_hash if user else _DUMMY_HASH
    )
    if user is None or not valid or not user.is_active:
        throttle.fail(limits)
        why = (
            "unbekannt" if user is None else "gesperrt" if not user.is_active else "Passwort falsch"
        )
        log.warning("Anmeldung abgelehnt: Konto %r (%s) von %s", username[:40], why, ip)
        raise HTTPException(401, "Benutzername oder Passwort ist falsch")
    throttle.reset(pair)
    log.info("Anmeldung: Konto %r von %s", username, ip)
    if new_hash:
        user.password_hash = new_hash
    return user


async def confirm_password(user: User, password: str) -> None:
    """Zweite Abfrage vor heiklen Aktionen, falls jemand eine offene Sitzung übernimmt."""
    limits = {f"confirm:{user.id}": 10}
    throttle.check(limits)
    if not await to_thread.run_sync(hasher.verify, password, user.password_hash):
        throttle.fail(limits)
        raise HTTPException(403, "Das Passwort ist falsch")


async def create_session(db: AsyncSession, user: User, user_agent: str, settings: Settings) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=hash_token(token),
            user_id=user.id,
            user_agent=user_agent[:300],
            last_seen_at=now(),
            expires_at=now() + timedelta(days=settings.session_days),
        )
    )
    return token


async def end_sessions(db: AsyncSession, user_id: int, keep: LoginSession | None = None) -> None:
    query = delete(LoginSession).where(LoginSession.user_id == user_id)
    if keep is not None:
        query = query.where(LoginSession.id != keep.id)
    await db.execute(query)


async def create_invite(
    db: AsyncSession,
    settings: Settings,
    *,
    user_id: int | None = None,
    note: str = "",
    is_admin: bool = False,
) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    expires = now() + timedelta(hours=settings.invite_hours)
    db.add(
        Invite(
            token_hash=hash_token(token),
            user_id=user_id,
            note=note,
            is_admin=is_admin,
            expires_at=expires,
        )
    )
    # Hinter dem #, damit das Token nie in Server- oder Proxy-Logs landet.
    return f"{settings.public_url}/einladung#{token}", expires


async def ensure_other_admin(db: AsyncSession, user: User) -> None:
    others = await db.scalars(
        select(User.id).where(User.is_admin, User.is_active, User.id != user.id).with_for_update()
    )
    if not others.all():
        raise HTTPException(409, "Es muss mindestens ein aktiver Admin übrig bleiben")


async def is_first_account(db: AsyncSession) -> bool:
    """Sperrt bis zum Ende der Transaktion, damit nicht zwei gleichzeitig die ersten sind."""
    await db.execute(select(func.pg_advisory_xact_lock(727002)))
    return not await user_count(db)


async def user_count(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(User)) or 0
