from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from sqlalchemy import delete, select

from vitalboard.accounts import passkeys, service
from vitalboard.accounts.deps import ClientIp, Config, CurrentSession, CurrentUser
from vitalboard.accounts.models import Invite, LoginSession, Passkey, User
from vitalboard.accounts.schemas import (
    AppConfig,
    InviteAccept,
    InviteInfo,
    InviteToken,
    LoginIn,
    MeOut,
    MeUpdate,
    PasskeyLoginIn,
    PasskeyOptions,
    PasskeyOut,
    PasskeyRegisterIn,
    PasswordChange,
    PasswordConfirm,
    SessionOut,
    SetupIn,
)
from vitalboard.accounts.throttle import throttle
from vitalboard.config import Settings
from vitalboard.db import Db

auth = APIRouter(prefix="/auth", tags=["auth"])
me = APIRouter(prefix="/me", tags=["me"])

UserAgent = Annotated[str, Header(alias="user-agent", include_in_schema=False)]


def set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        settings.session_cookie,
        token,
        max_age=settings.session_days * 86400,
        path="/",
        httponly=True,
        secure=settings.secure,
        samesite="strict",
    )


@auth.get("/config")
async def config(db: Db, settings: Config) -> AppConfig:
    return AppConfig(
        passkeys=settings.passkeys_available,
        setup=not await service.user_count(db),
        min_password_length=settings.min_password_length,
    )


@auth.post("/setup", status_code=201)
async def setup(
    data: SetupIn,
    response: Response,
    db: Db,
    settings: Config,
    user_agent: UserAgent = "",
) -> MeOut:
    """Das erste Konto, ohne Einladung. Es ist immer Admin."""
    password_hash = await service.hash_password(data.password)
    if not await service.is_first_account(db):
        raise HTTPException(409, "Es gibt schon ein Konto. Bitte melde dich an.")
    user = User(
        username=data.username,
        display_name=data.display_name,
        password_hash=password_hash,
        is_admin=True,
    )
    db.add(user)
    # Links aus der Zeit vor dem ersten Konto sollen niemanden mehr zum Admin machen.
    await db.execute(delete(Invite))
    await db.flush()
    set_cookie(response, await service.create_session(db, user, user_agent, settings), settings)
    return MeOut.model_validate(user)


@auth.post("/login")
async def login(
    data: LoginIn,
    response: Response,
    db: Db,
    settings: Config,
    ip: ClientIp,
    user_agent: UserAgent = "",
) -> MeOut:
    user = await service.verify_login(db, data.username, data.password, ip)
    set_cookie(response, await service.create_session(db, user, user_agent, settings), settings)
    return MeOut.model_validate(user)


@auth.post("/passkey/options")
async def passkey_login_options(db: Db, settings: Config) -> PasskeyOptions:
    return await passkeys.login_options(db, settings)


@auth.post("/passkey/login")
async def passkey_login(
    data: PasskeyLoginIn, response: Response, db: Db, settings: Config, user_agent: UserAgent = ""
) -> MeOut:
    user = await passkeys.login(db, data, settings)
    set_cookie(response, await service.create_session(db, user, user_agent, settings), settings)
    return MeOut.model_validate(user)


@auth.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: Db, settings: Config) -> None:
    if token := request.cookies.get(settings.session_cookie):
        await db.execute(
            delete(LoginSession).where(LoginSession.token_hash == service.hash_token(token))
        )
    response.delete_cookie(
        settings.session_cookie, path="/", httponly=True, secure=settings.secure, samesite="strict"
    )


async def _open_invite(db: Db, token: str, ip: str) -> Invite:
    limits = {f"invite:{ip}": 20}
    throttle.check(limits)
    invite = await db.scalar(
        select(Invite)
        .where(Invite.token_hash == service.hash_token(token), Invite.expires_at > service.now())
        .with_for_update()
    )
    if invite is None:
        throttle.fail(limits)
        raise HTTPException(404, "Der Link ist ungültig oder abgelaufen")
    return invite


@auth.post("/invite")
async def invite_info(data: InviteToken, db: Db, ip: ClientIp) -> InviteInfo:
    invite = await _open_invite(db, data.token, ip)
    user = await db.get(User, invite.user_id) if invite.user_id else None
    return InviteInfo(username=user.username if user else None)


@auth.post("/invite/accept")
async def accept_invite(
    data: InviteAccept,
    response: Response,
    db: Db,
    settings: Config,
    ip: ClientIp,
    user_agent: UserAgent = "",
) -> MeOut:
    invite = await _open_invite(db, data.token, ip)
    password_hash = await service.hash_password(data.password)
    if invite.user_id:
        user = await db.get_one(User, invite.user_id)
        if not user.is_active:
            raise HTTPException(403, "Dieses Konto ist gesperrt")
        user.password_hash = password_hash
        await service.end_sessions(db, user.id)
    else:
        if not data.username or not data.display_name:
            raise HTTPException(422, "Benutzername und Name fehlen")
        if await db.scalar(select(User.id).where(User.username == data.username)):
            raise HTTPException(409, "Dieser Benutzername ist schon vergeben")
        user = User(
            username=data.username,
            display_name=data.display_name,
            password_hash=password_hash,
            is_admin=await service.is_first_account(db) or invite.is_admin,
        )
        db.add(user)
    await db.delete(invite)
    await db.flush()
    set_cookie(response, await service.create_session(db, user, user_agent, settings), settings)
    return MeOut.model_validate(user)


@me.get("")
async def read_me(user: CurrentUser) -> MeOut:
    return MeOut.model_validate(user)


@me.patch("")
async def update_me(data: MeUpdate, user: CurrentUser) -> MeOut:
    if data.display_name is not None:
        user.display_name = data.display_name
    if data.preferences is not None:
        user.preferences = {
            **user.preferences,
            **data.preferences.model_dump(exclude_unset=True),
        }
    return MeOut.model_validate(user)


@me.post("/password", status_code=204)
async def change_password(data: PasswordChange, session: CurrentSession, db: Db) -> None:
    await service.confirm_password(session.user, data.current_password)
    session.user.password_hash = await service.hash_password(data.new_password)
    await service.end_sessions(db, session.user_id, keep=session)


@me.get("/sessions")
async def list_sessions(session: CurrentSession, db: Db) -> list[SessionOut]:
    rows = await db.scalars(
        select(LoginSession)
        .where(LoginSession.user_id == session.user_id, LoginSession.expires_at > service.now())
        .order_by(LoginSession.last_seen_at.desc())
    )
    return [
        SessionOut.model_validate(row).model_copy(update={"current": row.id == session.id})
        for row in rows
    ]


@me.delete("/sessions/{session_id}", status_code=204)
async def end_session(session_id: UUID, user: CurrentUser, db: Db) -> None:
    await db.execute(
        delete(LoginSession).where(LoginSession.id == session_id, LoginSession.user_id == user.id)
    )


@me.get("/passkeys")
async def list_passkeys(user: CurrentUser, db: Db) -> list[PasskeyOut]:
    rows = await db.scalars(
        select(Passkey).where(Passkey.user_id == user.id).order_by(Passkey.created_at)
    )
    return [PasskeyOut.model_validate(row) for row in rows]


@me.post("/passkeys/options")
async def passkey_options(
    data: PasswordConfirm, user: CurrentUser, db: Db, settings: Config
) -> PasskeyOptions:
    await service.confirm_password(user, data.password)
    return await passkeys.registration_options(db, user, settings)


@me.post("/passkeys", status_code=201)
async def add_passkey(
    data: PasskeyRegisterIn, user: CurrentUser, db: Db, settings: Config
) -> PasskeyOut:
    return PasskeyOut.model_validate(await passkeys.register(db, user, data, settings))


@me.delete("/passkeys/{passkey_id}", status_code=204)
async def delete_passkey(passkey_id: UUID, user: CurrentUser, db: Db) -> None:
    await db.execute(delete(Passkey).where(Passkey.id == passkey_id, Passkey.user_id == user.id))
