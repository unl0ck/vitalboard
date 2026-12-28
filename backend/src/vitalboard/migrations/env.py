from alembic import context
from sqlalchemy import create_engine, text

from vitalboard.config import get_settings
from vitalboard.models import Base

engine = create_engine(get_settings().database_url.get_secret_value())

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        # Verhindert, dass zwei Container gleichzeitig migrieren.
        connection.execute(text("SELECT pg_advisory_xact_lock(727001)"))
        context.run_migrations()
