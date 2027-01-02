"""Tests laufen gegen ein echtes PostgreSQL, siehe scripts/test-db.sh."""

import os
import tempfile
from collections.abc import Iterator
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import create_engine, text

URL = os.environ.setdefault(
    "VITALBOARD_DATABASE_URL", "postgresql+psycopg://postgres:test@127.0.0.1:55432/vitalboard_test"
)
if not urlsplit(URL).path.endswith("_test"):
    raise RuntimeError("Tests leeren die Datenbank: Der Name muss auf _test enden")
os.environ["VITALBOARD_PUBLIC_URL"] = "http://localhost:8000"
os.environ["VITALBOARD_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="vitalboard-test-")

from vitalboard.__main__ import migrate  # noqa: E402
from vitalboard.accounts import service  # noqa: E402
from vitalboard.accounts.throttle import throttle  # noqa: E402
from vitalboard.app import create_app  # noqa: E402
from vitalboard.config import get_settings  # noqa: E402
from vitalboard.db import get_engine, get_sessionmaker  # noqa: E402
from vitalboard.models import Base  # noqa: E402
from vitalboard.sync.freereps.router import requests  # noqa: E402
from vitalboard.sync.health_connect.router import batches  # noqa: E402

PASSWORD = "korrekt-pferd-batterie"
engine = create_engine(URL)
# Nur für Tests: Der echte Hash ist absichtlich langsam.
service.hasher = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))
service._DUMMY_HASH = service.hasher.hash("test")


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    with engine.begin() as db:
        db.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    migrate()


@pytest.fixture(autouse=True)
def clean(schema: None) -> None:
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as db:
        db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    throttle._failures.clear()
    batches._failures.clear()
    requests._failures.clear()


@pytest.fixture
def app_client() -> Iterator[TestClient]:
    # Der Pool hängt an der Event-Loop des TestClients, deshalb jedes Mal neu.
    get_engine.cache_clear()
    get_sessionmaker.cache_clear()
    with TestClient(create_app(get_settings()), base_url="http://localhost:8000") as client:
        yield client
