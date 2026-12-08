"""Persistensmodel for Project Financial Management (schema project_financials).

Tabellerne afspejler aggregatet: `projects` er aggregate root, og
`financial_snapshots` er entiteter i aggregatet (FK + cascade). Value objects
(Budget, Money, SnapshotFigures) er "flattened" til kolonner.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

SCHEMA = "project_financials"


class ProjectRow(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("working_budget > 0", name="working_budget_positive"),
        CheckConstraint("planned_hours > 0", name="planned_hours_positive"),
        CheckConstraint("contract_value >= 0", name="contract_value_non_negative"),
        CheckConstraint("planned_end_date > start_date", name="end_after_start"),
        CheckConstraint("status IN ('ACTIVE','COMPLETED')", name="status_valid"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    project_number: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    project_type: Mapped[str] = mapped_column(String(40), index=True)
    project_manager: Mapped[str] = mapped_column(String(120))
    start_date: Mapped[date] = mapped_column(Date)
    planned_end_date: Mapped[date] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3), default="DKK")
    working_budget: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    planned_hours: Mapped[Decimal] = mapped_column(Numeric(12, 1))
    contract_value: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    status: Mapped[str] = mapped_column(String(12), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)  # optimistic locking

    snapshots: Mapped[list["SnapshotRow"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="SnapshotRow.period_end"
    )

    __mapper_args__ = {"version_id_col": version}


class SnapshotRow(Base):
    __tablename__ = "financial_snapshots"
    __table_args__ = (
        UniqueConstraint("project_id", "period_end", name="uq_snapshot_project_period"),
        CheckConstraint("actual_cost >= 0", name="actual_cost_non_negative"),
        CheckConstraint("estimate_to_complete >= 0", name="etc_non_negative"),
        CheckConstraint("percent_complete BETWEEN 0 AND 100", name="percent_complete_range"),
        CheckConstraint("actual_hours >= 0", name="actual_hours_non_negative"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.projects.id", ondelete="CASCADE"), index=True
    )
    period_end: Mapped[date] = mapped_column(Date)
    actual_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    estimate_to_complete: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    percent_complete: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    actual_hours: Mapped[Decimal] = mapped_column(Numeric(12, 1))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    project: Mapped[ProjectRow] = relationship(back_populates="snapshots")
