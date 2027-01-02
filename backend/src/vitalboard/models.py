"""Lädt alle Tabellen, damit Alembic sie kennt. Neue Module hier eintragen."""

from vitalboard.accounts import models as accounts
from vitalboard.db import Base
from vitalboard.imports import models as imports
from vitalboard.samples import models as samples
from vitalboard.sync import models as sync
from vitalboard.workouts import models as workouts

__all__ = ["Base", "accounts", "imports", "samples", "sync", "workouts"]
