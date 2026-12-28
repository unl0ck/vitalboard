"""Zugriff auf die Testdatenbank ohne HTTP."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from vitalboard.accounts.models import User
from vitalboard.config import get_settings

TZ = ZoneInfo("Europe/Berlin")


def run_db[T](work: Callable[[AsyncSession], Awaitable[T]]) -> T:
    async def run() -> T:
        engine = create_async_engine(
            get_settings().database_url.get_secret_value(), poolclass=NullPool
        )
        try:
            async with AsyncSession(engine, expire_on_commit=False) as db:
                result = await work(db)
                await db.commit()
                return result
        finally:
            await engine.dispose()

    return asyncio.run(run())


async def add_user(db: AsyncSession, name: str) -> int:
    user = User(username=name, display_name=name, password_hash="x")
    db.add(user)
    await db.flush()
    return user.id


def local(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=TZ)
