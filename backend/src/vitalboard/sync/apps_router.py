"""Verbundene Apps verwalten (Oberfläche, Anmeldung per Sitzung)."""

import secrets
from datetime import datetime
from typing import Annotated
from urllib.parse import quote, urlencode
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select

from vitalboard.accounts import service
from vitalboard.accounts.deps import Config, CurrentUser
from vitalboard.accounts.schemas import DisplayName, Password, PasswordConfirm
from vitalboard.db import Db
from vitalboard.sync import tokens
from vitalboard.sync.models import ApiToken

router = APIRouter(prefix="/me/apps", tags=["apps"])


class AppOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    scope: str
    created_at: datetime
    last_used_at: datetime | None


class TokenIn(BaseModel):
    name: DisplayName
    password: Password


class TokenOut(BaseModel):
    token: str
    url: str


class PairingOut(BaseModel):
    code: str
    link: str
    expires_at: datetime


class AuthorizeIn(BaseModel):
    code_challenge: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]
    state: Annotated[str, Field(min_length=1, max_length=256)]
    device_name: Annotated[str, Field(max_length=200)] = ""


class Redirect(BaseModel):
    redirect: str


@router.get("")
async def list_apps(user: CurrentUser, db: Db) -> list[AppOut]:
    rows = await db.scalars(
        select(ApiToken).where(ApiToken.user_id == user.id).order_by(ApiToken.created_at)
    )
    return [AppOut.model_validate(row) for row in rows]


@router.delete("/{app_id}", status_code=204)
async def remove_app(app_id: UUID, user: CurrentUser, db: Db) -> None:
    await db.execute(delete(ApiToken).where(ApiToken.id == app_id, ApiToken.user_id == user.id))


@router.post("/token", status_code=201)
async def new_token(data: TokenIn, user: CurrentUser, db: Db, settings: Config) -> TokenOut:
    """Für Health Auto Export: Der Schlüssel wird nur jetzt angezeigt."""
    await service.confirm_password(user, data.password)
    secret, _ = await tokens.create_token(db, user.id, tokens.FREEREPS, data.name)
    return TokenOut(token=secret, url=f"{settings.public_url}/api/v1/ingest")


@router.post("/pairing", status_code=201)
async def new_pairing(
    data: PasswordConfirm, user: CurrentUser, db: Db, settings: Config
) -> PairingOut:
    """Code und QR-Link für HealthLog Sync."""
    await service.confirm_password(user, data.password)
    code = f"hcp_{secrets.token_hex(16)}"
    expires = await tokens.create_code(db, user.id, tokens.HEALTH_CONNECT, code, minutes=10)
    server = quote(settings.public_url, safe="")
    return PairingOut(
        code=code, link=f"healthlog-sync://pair?server={server}&code={code}", expires_at=expires
    )


@router.post("/authorize")
async def authorize(data: AuthorizeIn, user: CurrentUser, db: Db) -> Redirect:
    """„Erlauben“ auf der Seite, die FreeReps im Browser öffnet."""
    code = secrets.token_urlsafe(32)
    await tokens.create_code(
        db,
        user.id,
        tokens.FREEREPS,
        code,
        minutes=5,
        challenge=data.code_challenge,
        device_name=data.device_name,
    )
    return Redirect(
        redirect=f"freereps://app-login?{urlencode({'code': code, 'state': data.state})}"
    )
