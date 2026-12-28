from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from vitalboard.accounts.models import LoginSession, User
from vitalboard.accounts.service import hash_token, now
from vitalboard.config import Settings, get_settings
from vitalboard.db import Db

Config = Annotated[Settings, Depends(get_settings)]


async def current_session(request: Request, db: Db, settings: Config) -> LoginSession:
    unauthorized = HTTPException(401, "Bitte anmelden")
    token = request.cookies.get(settings.session_cookie)
    if not token:
        raise unauthorized
    session = await db.scalar(
        select(LoginSession).where(
            LoginSession.token_hash == hash_token(token),
            LoginSession.expires_at > now(),
            LoginSession.last_seen_at > now() - timedelta(days=settings.session_idle_days),
        )
    )
    if session is None or not session.user.is_active:
        raise unauthorized
    if session.last_seen_at < now() - timedelta(minutes=5):
        session.last_seen_at = now()
    return session


CurrentSession = Annotated[LoginSession, Depends(current_session)]


async def current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


async def current_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Nur für Admins")
    return user


CurrentAdmin = Annotated[User, Depends(current_admin)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unbekannt"


ClientIp = Annotated[str, Depends(client_ip)]
