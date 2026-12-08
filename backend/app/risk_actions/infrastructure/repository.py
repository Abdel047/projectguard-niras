"""Repository for RiskAlert-aggregatet."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.risk_actions.domain.model import (
    ACTIVE_STATUSES,
    AlertStatus,
    MitigationAction,
    RiskAlert,
    StatusChange,
)
from app.risk_actions.infrastructure.orm import AlertStatusHistoryRow, MitigationActionRow, RiskAlertRow


def _to_domain(r: RiskAlertRow) -> RiskAlert:
    return RiskAlert(
        id=r.id, project_id=r.project_id, risk_type=r.risk_type, assessment_id=r.assessment_id,
        latest_probability=r.latest_probability, priority=r.priority, status=r.status, owner=r.owner,
        created_at=r.created_at, closed_at=r.closed_at, closure_note=r.closure_note,
        actions=[MitigationAction(a.id, a.description, a.responsible, a.due_date, a.registered_by, a.registered_at)
                 for a in r.actions],
        history=[StatusChange(AlertStatus(h.from_status) if h.from_status else None, AlertStatus(h.to_status),
                              h.changed_by, h.changed_at, h.note) for h in r.history],
    )


class RiskAlertRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    def _q(self):
        return select(RiskAlertRow).options(selectinload(RiskAlertRow.actions), selectinload(RiskAlertRow.history))

    def get(self, alert_id: uuid.UUID) -> RiskAlert | None:
        r = self.s.scalar(self._q().where(RiskAlertRow.id == alert_id))
        return _to_domain(r) if r else None

    def active_for(self, project_id: uuid.UUID, risk_type: str) -> RiskAlert | None:
        r = self.s.scalar(self._q().where(
            RiskAlertRow.project_id == project_id, RiskAlertRow.risk_type == risk_type,
            RiskAlertRow.status.in_([s.value for s in ACTIVE_STATUSES])).with_for_update())
        return _to_domain(r) if r else None

    def list(self, status: str | None = None, project_id: uuid.UUID | None = None) -> list[RiskAlert]:
        q = self._q().order_by(RiskAlertRow.created_at.desc())
        if status:
            q = q.where(RiskAlertRow.status == status)
        if project_id:
            q = q.where(RiskAlertRow.project_id == project_id)
        return [_to_domain(r) for r in self.s.scalars(q)]

    def save(self, a: RiskAlert) -> None:
        r = self.s.scalar(self._q().where(RiskAlertRow.id == a.id))
        if r is None:
            r = RiskAlertRow(id=a.id, project_id=a.project_id, risk_type=a.risk_type, created_at=a.created_at)
            self.s.add(r)
        r.assessment_id, r.latest_probability = a.assessment_id, a.latest_probability
        r.priority, r.status, r.owner = a.priority.value, a.status.value, a.owner
        r.closed_at, r.closure_note = a.closed_at, a.closure_note
        known_actions = {x.id for x in r.actions}
        for act in a.actions:
            if act.id not in known_actions:
                r.actions.append(MitigationActionRow(
                    id=act.id, description=act.description, responsible=act.responsible,
                    due_date=act.due_date, registered_by=act.registered_by, registered_at=act.registered_at))
        for h in a.history[len(r.history):]:  # historikken er append-only
            r.history.append(AlertStatusHistoryRow(
                from_status=h.from_status.value if h.from_status else None, to_status=h.to_status.value,
                changed_by=h.changed_by, changed_at=h.changed_at, note=h.note))
