"""Lädt alle Tabellen, damit Alembic sie kennt. Neue Module hier eintragen."""

from vitalboard.accounts import models as accounts
from vitalboard.db import Base

__all__ = ["Base", "accounts"]
