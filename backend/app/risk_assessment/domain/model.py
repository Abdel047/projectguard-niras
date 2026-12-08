"""Bounded context: Project Risk Assessment.

Ansvar: prædiktive risikovurderinger, risikoscorer og risikoklassifikation.
Aggregate root er `RiskAssessment`. En vurdering er uforanderlig, når den er
oprettet: historiske vurderinger må ikke overskrives, og hver vurdering kan
spores til præcis ét finansielt snapshot og én modelversion.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.shared.domain import AggregateRoot, DomainError, DomainEvent, new_id, utcnow


class RiskType(StrEnum):
    BUDGET_OVERRUN = "BUDGET_OVERRUN"


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class RiskScore:
    """Value object: sandsynlighed for budgetoverskridelse ved projektafslutning (0–1)."""

    probability: float

    def __post_init__(self) -> None:
        if not (0.0 <= float(self.probability) <= 1.0):
            raise DomainError("En risikoscore skal ligge mellem 0 og 1")

    @property
    def percent(self) -> float:
        return round(self.probability * 100, 1)


@dataclass(frozen=True)
class RiskThresholds:
    """Value object: grænser for klassifikation. Konfigureres af en administrator."""

    medium: float = 0.40
    high: float = 0.70

    def __post_init__(self) -> None:
        if not (0.0 < self.medium < self.high < 1.0):
            raise DomainError("Grænserne skal opfylde 0 < medium < høj < 1")

    def classify(self, score: RiskScore) -> RiskLevel:
        if score.probability >= self.high:
            return RiskLevel.HIGH
        if score.probability >= self.medium:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW


@dataclass(frozen=True)
class RiskFactor:
    """Value object: en forklarende faktor og dens bidrag til scoren (procentpoint)."""

    feature: str
    value: float
    contribution: float


# ---- Domain events ---------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class RiskAssessmentCompleted(DomainEvent):
    assessment_id: uuid.UUID
    project_id: uuid.UUID
    risk_level: RiskLevel
    probability: float


@dataclass(frozen=True, kw_only=True)
class HighRiskDetected(DomainEvent):
    """Udløser politikken 'opret risikoalarm ved høj risiko'."""

    assessment_id: uuid.UUID
    project_id: uuid.UUID
    risk_type: RiskType
    probability: float


# ---- Aggregate root --------------------------------------------------------


class RiskAssessment(AggregateRoot):
    def __init__(
        self,
        *,
        id: uuid.UUID,
        project_id: uuid.UUID,
        snapshot_id: uuid.UUID,
        risk_type: RiskType,
        score: RiskScore,
        level: RiskLevel,
        model_version: str,
        features: dict,
        factors: tuple[RiskFactor, ...],
        baseline_flag: bool,
        assessed_at: datetime,
    ) -> None:
        super().__init__()
        if not model_version:
            raise DomainError("En vurdering skal kunne spores til en modelversion")
        self.id = id
        self.project_id = project_id
        self.snapshot_id = snapshot_id
        self.risk_type = RiskType(risk_type)
        self.score = score
        self.level = RiskLevel(level)
        self.model_version = model_version
        self.features = dict(features)
        self.factors = tuple(factors)
        self.baseline_flag = baseline_flag
        self.assessed_at = assessed_at

    @classmethod
    def record(
        cls,
        *,
        project_id: uuid.UUID,
        snapshot_id: uuid.UUID,
        score: RiskScore,
        thresholds: RiskThresholds,
        model_version: str,
        features: dict,
        factors: tuple[RiskFactor, ...],
        baseline_flag: bool,
        risk_type: RiskType = RiskType.BUDGET_OVERRUN,
    ) -> RiskAssessment:
        level = thresholds.classify(score)
        a = cls(
            id=new_id(),
            project_id=project_id,
            snapshot_id=snapshot_id,
            risk_type=risk_type,
            score=score,
            level=level,
            model_version=model_version,
            features=features,
            factors=factors,
            baseline_flag=baseline_flag,
            assessed_at=utcnow(),
        )
        a._raise(
            RiskAssessmentCompleted(
                assessment_id=a.id, project_id=project_id, risk_level=level,
                probability=score.probability,
            )
        )
        if level is RiskLevel.HIGH:
            a._raise(
                HighRiskDetected(
                    assessment_id=a.id, project_id=project_id, risk_type=risk_type,
                    probability=score.probability,
                )
            )
        return a
