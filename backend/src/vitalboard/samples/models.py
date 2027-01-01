from datetime import date, datetime
from typing import Any

from sqlalchemy import ForeignKey, Identity, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from vitalboard.db import Base


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("user_id", "name", "kind"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(12))


class SampleRecord(Base):
    """Rohwert. Der Primärschlüssel verhindert, dass derselbe Wert zweimal landet."""

    __tablename__ = "samples"
    __table_args__ = (
        Index(
            "ix_samples_user_id_external_id",
            "user_id",
            "external_id",
            postgresql_where=text("external_id IS NOT NULL"),
        ),
    )

    # Bewusst ohne Fremdschlüssel auf users: Gelöscht wird über source_id, und jede
    # zusätzliche Prüfung kostet beim Import Millionen einzelner Abfragen.
    user_id: Mapped[int] = mapped_column(primary_key=True)
    metric: Mapped[str] = mapped_column(String(40), primary_key=True)
    start_at: Mapped[datetime] = mapped_column(primary_key=True)
    end_at: Mapped[datetime] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[float] = mapped_column(primary_key=True)
    low: Mapped[float | None]
    high: Mapped[float | None]
    external_id: Mapped[str | None] = mapped_column(String(80))


class DailyRecord(Base):
    """Tageswert, jederzeit aus samples neu berechenbar."""

    __tablename__ = "daily"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    metric: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    value: Mapped[float]
    low: Mapped[float]
    high: Mapped[float]
    count: Mapped[int]
    extra: Mapped[dict[str, Any]] = mapped_column(default=dict)
