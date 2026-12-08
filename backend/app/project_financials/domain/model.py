"""Bounded context: Project Financial Management.

Ansvar: projekter, budgetgrundlag og økonomiske snapshots over tid.
Aggregate root er `Project`. Et projekt ejer sine `FinancialSnapshot`-entiteter,
fordi reglerne om rækkefølge og akkumuleret omkostning kræver, at alle
snapshots for ét projekt valideres samlet (én konsistensgrænse).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.shared.domain import AggregateRoot, DomainError, DomainEvent, Money, new_id


class ProjectType(StrEnum):
    """Forenklede projekttyper. [A] Inspireret af NIRAS' offentlige forretningsområder,
    ikke NIRAS' interne klassifikation."""

    BUILDINGS = "BUILDINGS"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    ENVIRONMENT = "ENVIRONMENT"
    ENERGY = "ENERGY"
    DEVELOPMENT_CONSULTING = "DEVELOPMENT_CONSULTING"


class ProjectStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class Budget:
    """Value object: projektets godkendte budgetgrundlag (Working Budget)."""

    working_budget: Money
    planned_hours: Decimal
    contract_value: Money

    def __post_init__(self) -> None:
        if self.working_budget.amount <= 0:
            raise DomainError("Working Budget skal være større end 0")
        if Decimal(self.planned_hours) <= 0:
            raise DomainError("Planlagte timer skal være større end 0")
        if self.contract_value.is_negative():
            raise DomainError("Kontraktværdien kan ikke være negativ")
        if self.contract_value.currency != self.working_budget.currency:
            raise DomainError("Budget og kontraktværdi skal være i samme valuta")


@dataclass(frozen=True)
class SnapshotFigures:
    """Value object: de tal, projektlederen/økonomi indberetter for en periode."""

    actual_cost: Money  # akkumuleret Actual Cost (AC)
    estimate_to_complete: Money  # ETC: forventet restomkostning
    percent_complete: Decimal  # færdiggørelsesgrad 0–100
    actual_hours: Decimal  # akkumulerede timer

    def __post_init__(self) -> None:
        if self.actual_cost.is_negative() or self.estimate_to_complete.is_negative():
            raise DomainError("Omkostninger kan ikke være negative")
        if not (Decimal(0) <= Decimal(self.percent_complete) <= Decimal(100)):
            raise DomainError("Færdiggørelsesgrad skal ligge mellem 0 og 100 %")
        if Decimal(self.actual_hours) < 0:
            raise DomainError("Timeforbrug kan ikke være negativt")


@dataclass
class FinancialSnapshot:
    """Entitet: projektets økonomiske status ved en periodes udgang.

    Har identitet, fordi en risikovurdering skal kunne spores til præcis
    ét snapshot. Snapshots ændres aldrig efter registrering (historik).
    """

    id: uuid.UUID
    period_end: date
    figures: SnapshotFigures

    # Afledte nøgletal (generelle Earned Value-definitioner, ikke NIRAS-interne)
    def estimate_at_completion(self) -> Money:
        return self.figures.actual_cost + self.figures.estimate_to_complete

    def budget_variance(self, budget: Budget) -> Money:
        return budget.working_budget - self.estimate_at_completion()

    def earned_value(self, budget: Budget) -> Money:
        return Money(
            budget.working_budget.amount * Decimal(self.figures.percent_complete) / 100,
            budget.working_budget.currency,
        )

    def cost_performance_index(self, budget: Budget) -> float | None:
        if self.figures.actual_cost.amount == 0:
            return None
        return self.earned_value(budget).ratio_to(self.figures.actual_cost)


# ---- Domain events ---------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class ProjectCreated(DomainEvent):
    project_id: uuid.UUID
    project_number: str


@dataclass(frozen=True, kw_only=True)
class ProjectFinancialsUpdated(DomainEvent):
    """Pivotal event: udløser politikken 'vurdér risiko ved nye økonomital'."""

    project_id: uuid.UUID
    snapshot_id: uuid.UUID
    period_end: date


@dataclass(frozen=True, kw_only=True)
class ProjectCompleted(DomainEvent):
    project_id: uuid.UUID
    final_cost: Decimal


# ---- Aggregate root --------------------------------------------------------


class Project(AggregateRoot):
    def __init__(
        self,
        *,
        id: uuid.UUID,
        project_number: str,
        name: str,
        project_type: ProjectType,
        project_manager: str,
        start_date: date,
        planned_end_date: date,
        budget: Budget,
        status: ProjectStatus = ProjectStatus.ACTIVE,
        snapshots: list[FinancialSnapshot] | None = None,
    ) -> None:
        super().__init__()
        if not project_number.strip():
            raise DomainError("Projektnummer er påkrævet")
        if not name.strip():
            raise DomainError("Projektnavn er påkrævet")
        if planned_end_date <= start_date:
            raise DomainError("Planlagt slutdato skal ligge efter startdatoen")
        self.id = id
        self.project_number = project_number.strip()
        self.name = name.strip()
        self.project_type = ProjectType(project_type)
        self.project_manager = project_manager.strip()
        self.start_date = start_date
        self.planned_end_date = planned_end_date
        self.budget = budget
        self.status = ProjectStatus(status)
        self._snapshots: list[FinancialSnapshot] = sorted(
            snapshots or [], key=lambda s: s.period_end
        )

    # Factory
    @classmethod
    def create(cls, **kwargs) -> Project:
        project = cls(id=new_id(), status=ProjectStatus.ACTIVE, snapshots=[], **kwargs)
        project._raise(ProjectCreated(project_id=project.id, project_number=project.project_number))
        return project

    @property
    def snapshots(self) -> tuple[FinancialSnapshot, ...]:
        return tuple(self._snapshots)

    @property
    def latest_snapshot(self) -> FinancialSnapshot | None:
        return self._snapshots[-1] if self._snapshots else None

    def record_snapshot(self, period_end: date, figures: SnapshotFigures) -> FinancialSnapshot:
        """Command: registrér projektets økonomi for en periode.

        Invarianter:
        - der kan ikke registreres på et afsluttet projekt
        - perioden skal ligge efter projektstart og efter seneste snapshot
        - akkumuleret Actual Cost og timer kan ikke falde
        - valuta skal matche budgettet
        """
        if self.status is ProjectStatus.COMPLETED:
            raise DomainError("Der kan ikke registreres økonomi på et afsluttet projekt")
        if period_end < self.start_date:
            raise DomainError("Perioden kan ikke ligge før projektets startdato")
        if figures.actual_cost.currency != self.budget.working_budget.currency:
            raise DomainError("Snapshot skal være i projektets budgetvaluta")
        last = self.latest_snapshot
        if last is not None:
            if period_end <= last.period_end:
                raise DomainError("Et nyt snapshot skal ligge efter det seneste snapshot")
            if figures.actual_cost.amount < last.figures.actual_cost.amount:
                raise DomainError("Akkumuleret Actual Cost kan ikke falde")
            if Decimal(figures.actual_hours) < Decimal(last.figures.actual_hours):
                raise DomainError("Akkumulerede timer kan ikke falde")

        snapshot = FinancialSnapshot(id=new_id(), period_end=period_end, figures=figures)
        self._snapshots.append(snapshot)
        self._raise(
            ProjectFinancialsUpdated(
                project_id=self.id, snapshot_id=snapshot.id, period_end=period_end
            )
        )
        return snapshot

    def complete(self) -> None:
        """Command: afslut projektet. Kræver et snapshot med 100 % færdiggørelse."""
        if self.status is ProjectStatus.COMPLETED:
            raise DomainError("Projektet er allerede afsluttet")
        last = self.latest_snapshot
        if last is None or Decimal(last.figures.percent_complete) < 100:
            raise DomainError("Et projekt kan kun afsluttes med et snapshot på 100 %")
        self.status = ProjectStatus.COMPLETED
        self._raise(ProjectCompleted(project_id=self.id, final_cost=last.figures.actual_cost.amount))


@dataclass
class ProjectFilter:
    search: str | None = None
    status: ProjectStatus | None = None
    project_type: ProjectType | None = None
