"""Generic subdomain: identitet, roller og audit log (schema identity) samt eventlog (schema integration)."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

ROLES = ("ADMIN", "PROJECT_MANAGER", "CONTROLLER", "VIEWER")


class UserRow(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('ADMIN','PROJECT_MANAGER','CONTROLLER','VIEWER')", name="role_valid"),
        {"schema": "identity"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))  # bcrypt – aldrig klartekst
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLogRow(Base):
    """Hvem gjorde hvad hvornår (sporbarhed og efterforskning af misbrug). Append-only."""

    __tablename__ = "audit_log"
    __table_args__ = {"schema": "identity"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    username: Mapped[str] = mapped_column(String(80), index=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)


class DomainEventLogRow(Base):
    """Alle publicerede domain events, gemt i samme transaktion som aggregatet."""

    __tablename__ = "domain_event_log"
    __table_args__ = {"schema": "integration"}

    event_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    event_name: Mapped[str] = mapped_column(String(60), index=True)
    aggregate_id: Mapped[str | None] = mapped_column(String(64), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    dispatched: Mapped[bool] = mapped_column(Boolean, default=False)
