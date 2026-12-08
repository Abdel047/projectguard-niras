"""Persistensmodel for Project Risk Assessment (schema risk_assessment).

`project_id` og `snapshot_id` er referencer på ID til en anden bounded context
og har derfor bevidst ingen fremmednøgle på tværs af schemas (kontekst-autonomi).
Sporbarheden sikres af ACL'en, der kun vurderer eksisterende snapshots, og af
NOT NULL. Rækker er append-only (en trigger afviser UPDATE/DELETE).
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

SCHEMA = "risk_assessment"


class RiskAssessmentRow(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint("probability BETWEEN 0 AND 1", name="probability_range"),
        CheckConstraint("risk_level IN ('LOW','MEDIUM','HIGH')", name="risk_level_valid"),
        # Idempotens: samme snapshot vurderes kun én gang pr. modelversion
        UniqueConstraint("snapshot_id", "model_version", "risk_type", name="uq_assessment_snapshot_model"),
        {"schema": SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(index=True)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(index=True)
    risk_type: Mapped[str] = mapped_column(String(30))
    probability: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(10), index=True)
    model_version: Mapped[str] = mapped_column(String(50))
    features: Mapped[dict] = mapped_column(JSONB)
    factors: Mapped[list] = mapped_column(JSONB)
    baseline_flag: Mapped[bool] = mapped_column(Boolean)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RiskSettingsRow(Base):
    """Konfigurerbare risikogrænser (én række)."""

    __tablename__ = "risk_settings"
    __table_args__ = (
        CheckConstraint("medium_threshold > 0 AND medium_threshold < high_threshold AND high_threshold < 1",
                        name="thresholds_ordered"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    medium_threshold: Mapped[float] = mapped_column(Float, default=0.40)
    high_threshold: Mapped[float] = mapped_column(Float, default=0.70)
    updated_by: Mapped[str] = mapped_column(String(120), default="system")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
