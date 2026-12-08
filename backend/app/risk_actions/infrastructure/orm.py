"""Persistensmodel for Risk Action Management (schema risk_actions).

Invarianten "højst én aktiv alarm pr. projekt og risikotype" håndhæves i
domænet (AlertRaisingPolicy) OG af et partielt unikt indeks i databasen, som
beskytter mod samtidige requests (race conditions).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

SCHEMA = "risk_actions"


class RiskAlertRow(Base):
    __tablename__ = "risk_alerts"
    __table_args__ = (
        CheckConstraint("status IN ('OPEN','IN_PROGRESS','CLOSED')", name="status_valid"),
        CheckConstraint("priority IN ('HIGH','CRITICAL')", name="priority_valid"),
        CheckConstraint("(status = 'CLOSED') = (closed_at IS NOT NULL)", name="closed_at_consistent"),
        Index("uq_one_active_alert_per_project_type", "project_id", "risk_type", unique=True,
              postgresql_where=text("status IN ('OPEN','IN_PROGRESS')")),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(index=True)
    risk_type: Mapped[str] = mapped_column(String(30))
    assessment_id: Mapped[uuid.UUID]
    latest_probability: Mapped[float] = mapped_column(Float)
    priority: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), index=True)
    owner: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closure_note: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(default=1)

    actions: Mapped[list["MitigationActionRow"]] = relationship(
        cascade="all, delete-orphan", order_by="MitigationActionRow.registered_at")
    history: Mapped[list["AlertStatusHistoryRow"]] = relationship(
        cascade="all, delete-orphan", order_by="AlertStatusHistoryRow.changed_at")

    __mapper_args__ = {"version_id_col": version}


class MitigationActionRow(Base):
    __tablename__ = "mitigation_actions"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA}.risk_alerts.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(Text)
    responsible: Mapped[str] = mapped_column(String(120))
    due_date: Mapped[date | None] = mapped_column(Date)
    registered_by: Mapped[str] = mapped_column(String(120))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AlertStatusHistoryRow(Base):
    __tablename__ = "alert_status_history"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA}.risk_alerts.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(12))
    to_status: Mapped[str] = mapped_column(String(12))
    changed_by: Mapped[str] = mapped_column(String(120))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    note: Mapped[str] = mapped_column(Text, default="")
