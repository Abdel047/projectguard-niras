"""Bounded context: Risk Action Management.

Ansvar: risikoalarmer, korrigerende handlinger (mitigation actions), status og
historik. Aggregate root er `RiskAlert`; `MitigationAction` er en entitet i
aggregatet, fordi reglerne for status og afslutning omfatter handlingerne.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from app.shared.domain import AggregateRoot, DomainError, DomainEvent, new_id, utcnow


class AlertStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    CLOSED = "CLOSED"


class AlertPriority(StrEnum):
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


ACTIVE_STATUSES = (AlertStatus.OPEN, AlertStatus.IN_PROGRESS)
CRITICAL_PROBABILITY = 0.85


@dataclass
class MitigationAction:
    """Entitet: en korrigerende handling registreret af projektlederen."""

    id: uuid.UUID
    description: str
    responsible: str
    due_date: date | None
    registered_by: str
    registered_at: datetime


@dataclass(frozen=True)
class StatusChange:
    """Value object i alarmens historik."""

    from_status: AlertStatus | None
    to_status: AlertStatus
    changed_by: str
    changed_at: datetime
    note: str = ""


# ---- Domain events ---------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class RiskAlertCreated(DomainEvent):
    alert_id: uuid.UUID
    project_id: uuid.UUID
    priority: AlertPriority


@dataclass(frozen=True, kw_only=True)
class RiskAlertEscalated(DomainEvent):
    alert_id: uuid.UUID
    assessment_id: uuid.UUID


@dataclass(frozen=True, kw_only=True)
class MitigationActionRegistered(DomainEvent):
    alert_id: uuid.UUID
    action_id: uuid.UUID


@dataclass(frozen=True, kw_only=True)
class RiskAlertClosed(DomainEvent):
    alert_id: uuid.UUID
    project_id: uuid.UUID


# ---- Aggregate root --------------------------------------------------------


class RiskAlert(AggregateRoot):
    def __init__(
        self,
        *,
        id: uuid.UUID,
        project_id: uuid.UUID,
        risk_type: str,
        assessment_id: uuid.UUID,
        latest_probability: float,
        priority: AlertPriority,
        status: AlertStatus,
        owner: str,
        created_at: datetime,
        closed_at: datetime | None = None,
        closure_note: str | None = None,
        actions: list[MitigationAction] | None = None,
        history: list[StatusChange] | None = None,
    ) -> None:
        super().__init__()
        self.id = id
        self.project_id = project_id
        self.risk_type = risk_type
        self.assessment_id = assessment_id
        self.latest_probability = latest_probability
        self.priority = AlertPriority(priority)
        self.status = AlertStatus(status)
        self.owner = owner
        self.created_at = created_at
        self.closed_at = closed_at
        self.closure_note = closure_note
        self._actions = list(actions or [])
        self._history = list(history or [])

    @staticmethod
    def _priority_for(probability: float) -> AlertPriority:
        return AlertPriority.CRITICAL if probability >= CRITICAL_PROBABILITY else AlertPriority.HIGH

    @classmethod
    def raise_for(
        cls, *, project_id: uuid.UUID, risk_type: str, assessment_id: uuid.UUID,
        probability: float, owner: str,
    ) -> RiskAlert:
        now = utcnow()
        alert = cls(
            id=new_id(), project_id=project_id, risk_type=risk_type,
            assessment_id=assessment_id, latest_probability=probability,
            priority=cls._priority_for(probability), status=AlertStatus.OPEN,
            owner=owner, created_at=now,
            history=[StatusChange(None, AlertStatus.OPEN, "system", now, "Oprettet automatisk")],
        )
        alert._raise(RiskAlertCreated(alert_id=alert.id, project_id=project_id, priority=alert.priority))
        return alert

    @property
    def actions(self) -> tuple[MitigationAction, ...]:
        return tuple(self._actions)

    @property
    def history(self) -> tuple[StatusChange, ...]:
        return tuple(self._history)

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    def _change_status(self, to: AlertStatus, by: str, note: str = "") -> None:
        self._history.append(StatusChange(self.status, to, by, utcnow(), note))
        self.status = to

    def escalate(self, *, assessment_id: uuid.UUID, probability: float) -> None:
        """En ny høj vurdering knyttes til den eksisterende aktive alarm i stedet for en ny alarm."""
        if not self.is_active:
            raise DomainError("En afsluttet alarm kan ikke eskaleres")
        self.assessment_id = assessment_id
        self.latest_probability = probability
        # Prioriteten kan stige, men aldrig falde automatisk.
        if self._priority_for(probability) is AlertPriority.CRITICAL:
            self.priority = AlertPriority.CRITICAL
        self._raise(RiskAlertEscalated(alert_id=self.id, assessment_id=assessment_id))

    def register_action(
        self, *, description: str, responsible: str, due_date: date | None, registered_by: str
    ) -> MitigationAction:
        if not self.is_active:
            raise DomainError("Der kan ikke registreres handlinger på en afsluttet alarm")
        if not description.strip():
            raise DomainError("En handling skal have en beskrivelse")
        if not responsible.strip():
            raise DomainError("En handling skal have en ansvarlig")
        action = MitigationAction(
            id=new_id(), description=description.strip(), responsible=responsible.strip(),
            due_date=due_date, registered_by=registered_by, registered_at=utcnow(),
        )
        self._actions.append(action)
        if self.status is AlertStatus.OPEN:
            self._change_status(AlertStatus.IN_PROGRESS, registered_by, "Første handling registreret")
        self._raise(MitigationActionRegistered(alert_id=self.id, action_id=action.id))
        return action

    def close(self, *, closed_by: str, note: str) -> None:
        if self.status is AlertStatus.CLOSED:
            raise DomainError("Alarmen er allerede afsluttet")
        if not self._actions:
            raise DomainError("En alarm kan først afsluttes, når der er registreret mindst én handling")
        if not note.strip():
            raise DomainError("Afslutning kræver en begrundelse")
        self._change_status(AlertStatus.CLOSED, closed_by, note.strip())
        self.closed_at = utcnow()
        self.closure_note = note.strip()
        self._raise(RiskAlertClosed(alert_id=self.id, project_id=self.project_id))


class AlertRaisingPolicy:
    """Domain service: håndhæver 'højst én aktiv alarm pr. projekt og risikotype'.

    Reglen spænder over flere aggregater og kan derfor ikke ligge i ét RiskAlert.
    Databasen har desuden et partielt unikt indeks som sidste forsvarslinje.
    """

    def handle_high_risk(
        self, *, existing_active: RiskAlert | None, project_id: uuid.UUID, risk_type: str,
        assessment_id: uuid.UUID, probability: float, owner: str,
    ) -> RiskAlert:
        if existing_active is not None:
            existing_active.escalate(assessment_id=assessment_id, probability=probability)
            return existing_active
        return RiskAlert.raise_for(
            project_id=project_id, risk_type=risk_type, assessment_id=assessment_id,
            probability=probability, owner=owner,
        )
