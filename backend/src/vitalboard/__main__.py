"""Kommandozeile: vitalboard serve | worker | migrate | rebuild | invite [--admin]"""

import argparse
import asyncio
import logging

import uvicorn
from alembic import command
from alembic.config import Config

from vitalboard.accounts import service
from vitalboard.config import get_settings
from vitalboard.db import get_engine, get_sessionmaker
from vitalboard.imports.worker import work_forever
from vitalboard.samples.daily import rebuild_all


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", "vitalboard:migrations")
    command.upgrade(config, "head")


async def create_link(*, is_admin: bool, only_if_empty: bool = False) -> str | None:
    settings = get_settings()
    try:
        async with get_sessionmaker()() as db:
            if only_if_empty and await service.user_count(db):
                return None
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


def serve() -> None:
    settings = get_settings()
    migrate()
    if url := asyncio.run(create_link(is_admin=True, only_if_empty=True)):
        print(f"Noch kein Konto vorhanden. Admin-Konto anlegen unter:\n\n  {url}\n", flush=True)
    uvicorn.run(
        "vitalboard.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        proxy_headers=True,
        forwarded_allow_ips=settings.trusted_proxies,
        server_header=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="vitalboard")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="Datenbank aktualisieren und Webserver starten")
    commands.add_parser("migrate", help="Nur die Datenbank aktualisieren")
    commands.add_parser("rebuild", help="Alle Tageswerte neu berechnen")
    commands.add_parser("worker", help="Hochgeladene Dateien einlesen")
    invite = commands.add_parser("invite", help="Einladungslink erzeugen")
    invite.add_argument("--admin", action="store_true")
    args = parser.parse_args()

    if args.command == "serve":
        serve()
    elif args.command == "migrate":
        migrate()
    elif args.command == "worker":
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        asyncio.run(work_forever())
    elif args.command == "rebuild":
        print(f"{asyncio.run(rebuild())} Reihen neu berechnet")
    else:
        print(asyncio.run(create_link(is_admin=args.admin)))


if __name__ == "__main__":
    main()
