"""Kommandozeile: vitalboard serve | worker | migrate | rebuild | invite [--admin]"""

import argparse
import asyncio
import logging

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from vitalboard import demo, observability
from vitalboard.accounts import service
from vitalboard.accounts.models import User
from vitalboard.config import get_settings
from vitalboard.db import get_engine, get_sessionmaker
from vitalboard.imports.worker import work_forever
from vitalboard.samples.daily import rebuild_all


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", "vitalboard:migrations")
    command.upgrade(config, "head")


async def create_link(*, is_admin: bool) -> str:
    settings = get_settings()
    try:
        async with get_sessionmaker()() as db:
            url, _ = await service.create_invite(db, settings, is_admin=is_admin)
            await db.commit()
            return url
    finally:
        await get_engine().dispose()


async def rebuild() -> int:
    try:
        async with get_sessionmaker()() as db:
            count = await rebuild_all(db, get_settings().tz)
            await db.commit()
            return count
    finally:
        await get_engine().dispose()


async def fill_demo(username: str) -> str:
    try:
        async with get_sessionmaker()() as db:
            user_id = await db.scalar(select(User.id).where(User.username == username.lower()))
            if user_id is None:
                return "Dieses Konto gibt es nicht"
            try:
                await demo.fill(db, user_id, get_settings().tz)
            except ValueError as error:
                return str(error)
            await db.commit()
            return "Beispieldaten angelegt"
    finally:
        await get_engine().dispose()


async def count_users() -> int:
    try:
        async with get_sessionmaker()() as db:
            return await service.user_count(db)
    finally:
        await get_engine().dispose()


def serve() -> None:
    settings = get_settings()
    migrate()
    if asyncio.run(count_users()) == 0:
        print(
            f"Noch kein Konto vorhanden. Lege das erste unter {settings.public_url} an.",
            flush=True,
        )
    shutdown = observability.configure(settings, "vitalboard")
    logging.getLogger("vitalboard").info("Server startet, öffentlich unter %s", settings.public_url)
    uvicorn.run(
        "vitalboard.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        proxy_headers=True,
        forwarded_allow_ips=settings.trusted_proxies,
        server_header=False,
        # Eigene Zeilen statt der Zugriffsliste von uvicorn.
        access_log=False,
        log_config=None,
    )
    shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(prog="vitalboard")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="Datenbank aktualisieren und Webserver starten")
    commands.add_parser("migrate", help="Nur die Datenbank aktualisieren")
    commands.add_parser("rebuild", help="Alle Tageswerte neu berechnen")
    commands.add_parser("worker", help="Hochgeladene Dateien einlesen")
    example = commands.add_parser("demo", help="Leeres Konto mit Beispieldaten füllen")
    example.add_argument("username")
    invite = commands.add_parser("invite", help="Einladungslink erzeugen")
    invite.add_argument("--admin", action="store_true")
    args = parser.parse_args()

    if args.command == "serve":
        serve()
    elif args.command == "migrate":
        migrate()
    elif args.command == "worker":
        shutdown = observability.configure(get_settings(), "vitalboard-worker")
        try:
            asyncio.run(work_forever())
        finally:
            shutdown()
    elif args.command == "demo":
        print(asyncio.run(fill_demo(args.username)))
    elif args.command == "rebuild":
        print(f"{asyncio.run(rebuild())} Reihen neu berechnet")
    else:
        print(asyncio.run(create_link(is_admin=args.admin)))


if __name__ == "__main__":
    main()
