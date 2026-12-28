"""Lädt alle Tabellen, damit Alembic sie kennt. Neue Module hier eintragen."""

from vitalboard.accounts import models as accounts
from vitalboard.db import Base
from vitalboard.samples import models as samples

__all__ = ["Base", "accounts", "samples"]
