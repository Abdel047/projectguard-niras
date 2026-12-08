"""Application services for Project Financial Management.

Tynde koordinatorer: henter aggregatet, kalder en domænemetode, gemmer.
Forretningsreglerne ligger i domænet – ikke her og ikke i API'et.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.identity.audit import audit
from app.project_financials.domain.model import (
    Budget,
    FinancialSnapshot,
    Project,
    ProjectFilter,
    ProjectType,
    SnapshotFigures,
)
from app.project_financials.infrastructure.repository import ProjectRepository
from app.shared.domain import DomainError, Money
from app.shared.messagebus import MessageBus


class NotFound(Exception):
    pass


@dataclass
class CreateProject:
    project_number: str
    name: str
    project_type: ProjectType
    project_manager: str
    start_date: date
    planned_end_date: date
    working_budget: Decimal
    planned_hours: Decimal
    contract_value: Decimal


@dataclass
class RecordSnapshot:
    period_end: date
    actual_cost: Decimal
    estimate_to_complete: Decimal
    percent_complete: Decimal
    actual_hours: Decimal


class ProjectFinancialsService:
    def __init__(self, bus: MessageBus) -> None:
        self.bus = bus

    def create_project(self, cmd: CreateProject, user: str) -> Project:
        def work(s, track):
            repo = ProjectRepository(s)
            if repo.number_exists(cmd.project_number.strip()):
                raise DomainError(f"Projektnummer {cmd.project_number} findes allerede")
            p = Project.create(
                project_number=cmd.project_number, name=cmd.name, project_type=cmd.project_type,
                project_manager=cmd.project_manager, start_date=cmd.start_date,
                planned_end_date=cmd.planned_end_date,
                budget=Budget(Money.dkk(cmd.working_budget), Decimal(cmd.planned_hours),
                              Money.dkk(cmd.contract_value)),
            )
            repo.add(track(p))
            audit(s, user, "CreateProject", "Project", p.id, {"project_number": p.project_number})
            return p
        return self.bus.execute(work)

    def record_snapshot(self, project_id: uuid.UUID, cmd: RecordSnapshot, user: str) -> FinancialSnapshot:
        def work(s, track):
            repo = ProjectRepository(s)
            p = repo.get(project_id)
            if p is None:
                raise NotFound("Projektet findes ikke")
            snap = track(p).record_snapshot(cmd.period_end, SnapshotFigures(
                Money.dkk(cmd.actual_cost), Money.dkk(cmd.estimate_to_complete),
                Decimal(cmd.percent_complete), Decimal(cmd.actual_hours)))
            repo.save(p)
            audit(s, user, "UpdateProjectFinancials", "Project", p.id, {"period_end": str(cmd.period_end)})
            return snap
        return self.bus.execute(work)

    def complete_project(self, project_id: uuid.UUID, user: str) -> Project:
        def work(s, track):
            repo = ProjectRepository(s)
            p = repo.get(project_id)
            if p is None:
                raise NotFound("Projektet findes ikke")
            track(p).complete()
            repo.save(p)
            audit(s, user, "CompleteProject", "Project", p.id, {})
            return p
        return self.bus.execute(work)

    def get(self, project_id: uuid.UUID) -> Project:
        def work(s, _):
            p = ProjectRepository(s).get(project_id)
            if p is None:
                raise NotFound("Projektet findes ikke")
            return p
        return self.bus.execute(work)

    def list(self, f: ProjectFilter) -> list[Project]:
        return self.bus.execute(lambda s, _: ProjectRepository(s).list(f))
