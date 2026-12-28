"""Nutzerverwaltung. Admins sehen Konten, aber nie Gesundheitsdaten."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, func, select

from vitalboard.accounts import service
from vitalboard.accounts.deps import Config, CurrentAdmin
from vitalboard.accounts.models import Invite, LoginSession, User
from vitalboard.accounts.schemas import InviteCreate, InviteLink, InviteOut, UserOut, UserUpdate
from vitalboard.db import Db

router = APIRouter(prefix="/admin", tags=["admin"])


async def _get_user(db: Db, user_id: int) -> User:
    if (user := await db.get(User, user_id)) is None:
        raise HTTPException(404, "Konto nicht gefunden")
    return user


@router.get("/users")
async def list_users(admin: CurrentAdmin, db: Db) -> list[UserOut]:
    last_seen = (
        select(func.max(LoginSession.last_seen_at))
        .where(LoginSession.user_id == User.id)
        .scalar_subquery()
    )
    rows = await db.execute(select(User, last_seen).order_by(User.created_at))
    return [
        UserOut.model_validate(user).model_copy(
            update={"last_seen_at": seen, "is_me": user.id == admin.id}
        )
        for user, seen in rows
    ]


@router.patch("/users/{user_id}", status_code=204)
async def update_user(user_id: int, data: UserUpdate, admin: CurrentAdmin, db: Db) -> None:
    user = await _get_user(db, user_id)
    if user.is_admin and (data.is_admin is False or data.is_active is False):
        await service.ensure_other_admin(db, user)
    if data.is_admin is not None:
        user.is_admin = data.is_admin
    if data.is_active is not None:
        user.is_active = data.is_active
        if not data.is_active:
            await service.end_sessions(db, user.id)


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, admin: CurrentAdmin, db: Db) -> None:
    user = await _get_user(db, user_id)
    if user.is_admin:
        await service.ensure_other_admin(db, user)
    # Alle Gesundheitsdaten hängen per ON DELETE CASCADE am Konto.
    await db.delete(user)


@router.post("/users/{user_id}/reset-link", status_code=201)
async def reset_link(user_id: int, admin: CurrentAdmin, db: Db, settings: Config) -> InviteLink:
    user = await _get_user(db, user_id)
    await db.execute(delete(Invite).where(Invite.user_id == user.id))
    url, expires = await service.create_invite(db, settings, user_id=user.id)
    return InviteLink(url=url, expires_at=expires)


@router.get("/invites")
async def list_invites(admin: CurrentAdmin, db: Db) -> list[InviteOut]:
    rows = await db.scalars(
        select(Invite)
        .where(Invite.user_id.is_(None), Invite.expires_at > service.now())
        .order_by(Invite.created_at.desc())
    )
    return [InviteOut.model_validate(row) for row in rows]


@router.post("/invites", status_code=201)
async def create_invite(
    data: InviteCreate, admin: CurrentAdmin, db: Db, settings: Config
) -> InviteLink:
    url, expires = await service.create_invite(db, settings, note=data.note, is_admin=data.is_admin)
    return InviteLink(url=url, expires_at=expires)


@router.delete("/invites/{invite_id}", status_code=204)
async def delete_invite(invite_id: UUID, admin: CurrentAdmin, db: Db) -> None:
    await db.execute(delete(Invite).where(Invite.id == invite_id))
