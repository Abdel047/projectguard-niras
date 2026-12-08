"""Repositories og Anti-Corruption Layer for Risk Assessment."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.project_financials.infrastructure.orm import ProjectRow, SnapshotRow
from app.risk_assessment.domain.features import ProjectFinancialHistory, SnapshotPoint
from app.risk_assessment.domain.model import RiskAssessment, RiskFactor, RiskScore, RiskThresholds
from app.risk_assessment.infrastructure.orm import RiskAssessmentRow, RiskSettingsRow


def _to_domain(r: RiskAssessmentRow) -> RiskAssessment:
    return RiskAssessment(
        id=r.id, project_id=r.project_id, snapshot_id=r.snapshot_id, risk_type=r.risk_type,
        score=RiskScore(r.probability), level=r.risk_level, model_version=r.model_version,
        features=r.features, factors=tuple(RiskFactor(**f) for f in r.factors),
        baseline_flag=r.baseline_flag, assessed_at=r.assessed_at,
    )


class RiskAssessmentRepository:
    """Append-only: der findes ingen update-metode."""

    def __init__(self, session: Session) -> None:
        self.s = session

    def add(self, a: RiskAssessment) -> None:
        self.s.add(RiskAssessmentRow(
            id=a.id, project_id=a.project_id, snapshot_id=a.snapshot_id, risk_type=a.risk_type.value,
            probability=a.score.probability, risk_level=a.level.value, model_version=a.model_version,
            features=a.features, factors=[f.__dict__ for f in a.factors],
            baseline_flag=a.baseline_flag, assessed_at=a.assessed_at,
        ))

    def get(self, assessment_id: uuid.UUID) -> RiskAssessment | None:
        r = self.s.get(RiskAssessmentRow, assessment_id)
        return _to_domain(r) if r else None

    def find_for_snapshot(self, snapshot_id: uuid.UUID, model_version: str) -> RiskAssessment | None:
        r = self.s.scalar(select(RiskAssessmentRow).where(
            RiskAssessmentRow.snapshot_id == snapshot_id, RiskAssessmentRow.model_version == model_version))
        return _to_domain(r) if r else None

    def list(self, project_id: uuid.UUID | None = None, level: str | None = None,
             limit: int = 500) -> list[RiskAssessment]:
        q = select(RiskAssessmentRow).order_by(RiskAssessmentRow.assessed_at.desc()).limit(limit)
        if project_id:
            q = q.where(RiskAssessmentRow.project_id == project_id)
        if level:
            q = q.where(RiskAssessmentRow.risk_level == level)
        return [_to_domain(r) for r in self.s.scalars(q)]


class RiskSettingsRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    def get(self) -> RiskThresholds:
        row = self.s.get(RiskSettingsRow, 1)
        return RiskThresholds(row.medium_threshold, row.high_threshold) if row else RiskThresholds()

    def save(self, t: RiskThresholds, updated_by: str) -> None:
        row = self.s.get(RiskSettingsRow, 1) or RiskSettingsRow(id=1)
        row.medium_threshold, row.high_threshold, row.updated_by = t.medium, t.high, updated_by
        self.s.add(row)


class ProjectFinancialsTranslator:
    """Anti-Corruption Layer: læser Project Financial Managements data og oversætter
    dem til Risk Assessments egen model (ProjectFinancialHistory). Risk Assessment
    afhænger dermed ikke af Project-aggregatet eller dets regler."""

    def __init__(self, session: Session) -> None:
        self.s = session

    def history_until(self, project_id: uuid.UUID, snapshot_id: uuid.UUID) -> ProjectFinancialHistory | None:
        p = self.s.get(ProjectRow, project_id)
        target = self.s.get(SnapshotRow, snapshot_id)
        if p is None or target is None or target.project_id != project_id:
            return None
        rows = self.s.scalars(select(SnapshotRow).where(
            SnapshotRow.project_id == project_id, SnapshotRow.period_end <= target.period_end,
        ).order_by(SnapshotRow.period_end)).all()
        return ProjectFinancialHistory(
            project_id=str(p.id), project_type=p.project_type, working_budget=float(p.working_budget),
            planned_hours=float(p.planned_hours), start_date=p.start_date, planned_end_date=p.planned_end_date,
            snapshots=tuple(SnapshotPoint(r.period_end, float(r.actual_cost), float(r.estimate_to_complete),
                                          float(r.percent_complete), float(r.actual_hours)) for r in rows),
        )

    def project_manager(self, project_id: uuid.UUID) -> str:
        p = self.s.get(ProjectRow, project_id)
        return p.project_manager if p else "ukendt"
