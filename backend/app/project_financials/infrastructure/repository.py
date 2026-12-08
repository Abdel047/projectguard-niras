"""Repository for Project-aggregatet: oversætter mellem domænemodel og tabeller.

Repositoryet gemmer og henter HELE aggregatet (projekt + snapshots), så
invarianterne altid valideres på et komplet aggregat. Eksisterende snapshots
opdateres aldrig – kun nye tilføjes.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.project_financials.domain.model import (
    Budget,
    FinancialSnapshot,
    Project,
    ProjectFilter,
    SnapshotFigures,
)
from app.project_financials.infrastructure.orm import ProjectRow, SnapshotRow
from app.shared.domain import Money


def _to_domain(row: ProjectRow) -> Project:
    cur = row.currency
    return Project(
        id=row.id, project_number=row.project_number, name=row.name,
        project_type=row.project_type, project_manager=row.project_manager,
        start_date=row.start_date, planned_end_date=row.planned_end_date,
        budget=Budget(Money(row.working_budget, cur), Decimal(row.planned_hours), Money(row.contract_value, cur)),
        status=row.status,
        snapshots=[
            FinancialSnapshot(
                id=s.id, period_end=s.period_end,
                figures=SnapshotFigures(Money(s.actual_cost, cur), Money(s.estimate_to_complete, cur),
                                        Decimal(s.percent_complete), Decimal(s.actual_hours)),
            )
            for s in row.snapshots
        ],
    )


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    def _row(self, project_id: uuid.UUID) -> ProjectRow | None:
        return self.s.scalar(
            select(ProjectRow).options(selectinload(ProjectRow.snapshots)).where(ProjectRow.id == project_id)
        )

    def get(self, project_id: uuid.UUID) -> Project | None:
        row = self._row(project_id)
        return _to_domain(row) if row else None

    def number_exists(self, project_number: str) -> bool:
        return self.s.scalar(select(ProjectRow.id).where(ProjectRow.project_number == project_number)) is not None

    def list(self, f: ProjectFilter) -> list[Project]:
        q = select(ProjectRow).options(selectinload(ProjectRow.snapshots)).order_by(ProjectRow.project_number)
        if f.search:
            # Parametriseret LIKE via SQLAlchemy – beskytter mod SQL injection
            term = f"%{f.search.strip()}%"
            q = q.where(or_(ProjectRow.name.ilike(term), ProjectRow.project_number.ilike(term),
                            ProjectRow.project_manager.ilike(term)))
        if f.status:
            q = q.where(ProjectRow.status == f.status.value)
        if f.project_type:
            q = q.where(ProjectRow.project_type == f.project_type.value)
        return [_to_domain(r) for r in self.s.scalars(q)]

    def add(self, p: Project) -> None:
        b = p.budget
        row = ProjectRow(
            id=p.id, project_number=p.project_number, name=p.name, project_type=p.project_type.value,
            project_manager=p.project_manager, start_date=p.start_date, planned_end_date=p.planned_end_date,
            currency=b.working_budget.currency, working_budget=b.working_budget.amount,
            planned_hours=b.planned_hours, contract_value=b.contract_value.amount, status=p.status.value,
        )
        self.s.add(row)
        self._sync_snapshots(row, p)

    def save(self, p: Project) -> None:
        row = self._row(p.id)
        if row is None:
            raise LookupError("Projektet findes ikke")
        row.status = p.status.value
        self._sync_snapshots(row, p)

    def _sync_snapshots(self, row: ProjectRow, p: Project) -> None:
        known = {s.id for s in row.snapshots}
        for s in p.snapshots:
            if s.id in known:
                continue  # historik overskrives aldrig
            f = s.figures
            row.snapshots.append(SnapshotRow(
                id=s.id, period_end=s.period_end, actual_cost=f.actual_cost.amount,
                estimate_to_complete=f.estimate_to_complete.amount,
                percent_complete=f.percent_complete, actual_hours=f.actual_hours,
            ))
