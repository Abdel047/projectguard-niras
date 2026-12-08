"""REST-endpoints for Risk Action Management."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.identity.security import MANAGE_ALERTS, READ, CurrentUser
from app.risk_actions.domain.model import RiskAlert

router = APIRouter(prefix="/api/risk-alerts", tags=["Risk Action Management"])


class ActionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    description: str = Field(min_length=3, max_length=2000)
    responsible: str = Field(min_length=1, max_length=120)
    due_date: date | None = None


class CloseIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    note: str = Field(min_length=3, max_length=2000)


class ActionOut(BaseModel):
    id: uuid.UUID
    description: str
    responsible: str
    due_date: date | None
    registered_by: str
    registered_at: datetime


class HistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    changed_by: str
    changed_at: datetime
    note: str


class AlertOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    risk_type: str
    assessment_id: uuid.UUID
    latest_probability: float
    priority: str
    status: str
    owner: str
    created_at: datetime
    closed_at: datetime | None
    closure_note: str | None
    actions: list[ActionOut]
    history: list[HistoryOut]


def out(a: RiskAlert) -> AlertOut:
    return AlertOut(
        id=a.id, project_id=a.project_id, risk_type=a.risk_type, assessment_id=a.assessment_id,
        latest_probability=a.latest_probability, priority=a.priority.value, status=a.status.value,
        owner=a.owner, created_at=a.created_at, closed_at=a.closed_at, closure_note=a.closure_note,
        actions=[ActionOut(**x.__dict__) for x in a.actions],
        history=[HistoryOut(from_status=h.from_status.value if h.from_status else None,
                            to_status=h.to_status.value, changed_by=h.changed_by, changed_at=h.changed_at,
                            note=h.note) for h in a.history],
    )


@router.get("", response_model=list[AlertOut])
def list_alerts(request: Request, status_: str | None = Query(None, alias="status"),
                project_id: uuid.UUID | None = None,
                _: CurrentUser = Depends(READ)):
    return [out(a) for a in request.app.state.actions.list(status_, project_id)]


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert(alert_id: uuid.UUID, request: Request, _: CurrentUser = Depends(READ)):
    return out(request.app.state.actions.get(alert_id))


@router.post("/{alert_id}/actions", response_model=ActionOut, status_code=status.HTTP_201_CREATED)
def register_action(alert_id: uuid.UUID, body: ActionIn, request: Request,
                    user: CurrentUser = Depends(MANAGE_ALERTS)):
    a = request.app.state.actions.register_action(alert_id, description=body.description,
                                                   responsible=body.responsible, due_date=body.due_date,
                                                   user=user.username)
    return ActionOut(**a.__dict__)


@router.post("/{alert_id}/close", response_model=AlertOut)
def close_alert(alert_id: uuid.UUID, body: CloseIn, request: Request, user: CurrentUser = Depends(MANAGE_ALERTS)):
    return out(request.app.state.actions.close(alert_id, note=body.note, user=user.username))
