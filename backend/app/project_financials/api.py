"""REST-endpoints for Project Financial Management. Kun input/output – ingen forretningsregler."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.identity.security import CREATE_PROJECT, READ, WRITE_FINANCIALS, CurrentUser
from app.project_financials.application import CreateProject, RecordSnapshot
from app.project_financials.domain.model import Project, ProjectFilter, ProjectStatus, ProjectType

router = APIRouter(prefix="/api/projects", tags=["Project Financial Management"])


class ProjectIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    project_number: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9\-_.]+$")
    name: str = Field(min_length=1, max_length=200)
    project_type: ProjectType
    project_manager: str = Field(min_length=1, max_length=120)
    start_date: date
    planned_end_date: date
    working_budget: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    planned_hours: Decimal = Field(gt=0, max_digits=12, decimal_places=1)
    contract_value: Decimal = Field(ge=0, max_digits=16, decimal_places=2)


class SnapshotIn(BaseModel):
    period_end: date
    actual_cost: Decimal = Field(ge=0, max_digits=16, decimal_places=2)
    estimate_to_complete: Decimal = Field(ge=0, max_digits=16, decimal_places=2)
    percent_complete: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    actual_hours: Decimal = Field(ge=0, max_digits=12, decimal_places=1)


class SnapshotOut(BaseModel):
    id: uuid.UUID
    period_end: date
    actual_cost: float
    estimate_to_complete: float
    estimate_at_completion: float
    budget_variance: float
    percent_complete: float
    actual_hours: float
    cost_performance_index: float | None


class ProjectOut(BaseModel):
    id: uuid.UUID
    project_number: str
    name: str
    project_type: ProjectType
    project_manager: str
    start_date: date
    planned_end_date: date
    status: ProjectStatus
    currency: str
    working_budget: float
    planned_hours: float
    contract_value: float
    latest: SnapshotOut | None
    snapshots: list[SnapshotOut] | None = None


def snapshot_out(p: Project, s) -> SnapshotOut:
    f = s.figures
    cpi = s.cost_performance_index(p.budget)
    return SnapshotOut(
        id=s.id, period_end=s.period_end, actual_cost=float(f.actual_cost.amount),
        estimate_to_complete=float(f.estimate_to_complete.amount),
        estimate_at_completion=float(s.estimate_at_completion().amount),
        budget_variance=float(s.budget_variance(p.budget).amount),
        percent_complete=float(f.percent_complete), actual_hours=float(f.actual_hours),
        cost_performance_index=round(cpi, 3) if cpi is not None else None,
    )


def project_out(p: Project, with_history: bool = False) -> ProjectOut:
    b = p.budget
    return ProjectOut(
        id=p.id, project_number=p.project_number, name=p.name, project_type=p.project_type,
        project_manager=p.project_manager, start_date=p.start_date, planned_end_date=p.planned_end_date,
        status=p.status, currency=b.working_budget.currency, working_budget=float(b.working_budget.amount),
        planned_hours=float(b.planned_hours), contract_value=float(b.contract_value.amount),
        latest=snapshot_out(p, p.latest_snapshot) if p.latest_snapshot else None,
        snapshots=[snapshot_out(p, s) for s in p.snapshots] if with_history else None,
    )


@router.get("", response_model=list[ProjectOut])
def list_projects(request: Request, search: str | None = None,
                  status_: ProjectStatus | None = Query(None, alias="status"),
                  project_type: ProjectType | None = None, _: CurrentUser = Depends(READ)):
    svc = request.app.state.projects
    return [project_out(p) for p in svc.list(ProjectFilter(search=search, status=status_, project_type=project_type))]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectIn, request: Request, user: CurrentUser = Depends(CREATE_PROJECT)):
    p = request.app.state.projects.create_project(CreateProject(**body.model_dump()), user.username)
    return project_out(p, True)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: uuid.UUID, request: Request, _: CurrentUser = Depends(READ)):
    return project_out(request.app.state.projects.get(project_id), True)


@router.post("/{project_id}/snapshots", response_model=SnapshotOut, status_code=status.HTTP_201_CREATED)
def record_snapshot(project_id: uuid.UUID, body: SnapshotIn, request: Request,
                    user: CurrentUser = Depends(WRITE_FINANCIALS)):
    svc = request.app.state.projects
    snap = svc.record_snapshot(project_id, RecordSnapshot(**body.model_dump()), user.username)
    return snapshot_out(svc.get(project_id), snap)


@router.post("/{project_id}/complete", response_model=ProjectOut)
def complete_project(project_id: uuid.UUID, request: Request, user: CurrentUser = Depends(WRITE_FINANCIALS)):
    return project_out(request.app.state.projects.complete_project(project_id, user.username), True)
