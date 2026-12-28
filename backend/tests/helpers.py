import asyncio

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD
from vitalboard.accounts import service
from vitalboard.config import get_settings


def new_token(client: TestClient, *, is_admin: bool = False) -> str:
    """Einladung direkt in der Datenbank anlegen, wie es die Kommandozeile tut."""
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.pool import NullPool

    async def run() -> str:
        engine = create_async_engine(
            get_settings().database_url.get_secret_value(), poolclass=NullPool
        )
        async with AsyncSession(engine) as db:
            url, _ = await service.create_invite(db, get_settings(), is_admin=is_admin)
            await db.commit()
            return url.split("#")[1]

    return asyncio.run(run())


def sign_up(client: TestClient, username: str, *, is_admin: bool = False) -> None:
    """Legt ein Konto an. Danach ist der Client als dieses Konto angemeldet."""
    response = client.post(
        "/api/auth/invite/accept",
        json={
            "token": new_token(client, is_admin=is_admin),
            "username": username,
            "display_name": username.title(),
            "password": PASSWORD,
        },
    )
    assert response.status_code == 200, response.text


def sign_in(client: TestClient, username: str, password: str = PASSWORD) -> int:
    client.cookies.clear()
    return client.post(
        "/api/auth/login", json={"username": username, "password": password}
    ).status_code
