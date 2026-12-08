"""Application services og politik for Risk Action Management."""

from __future__ import annotations

import uuid
from datetime import date

from app.identity.audit import audit
from app.project_financials.application import NotFound
from app.risk_actions.domain.model import AlertRaisingPolicy, MitigationAction, RiskAlert
from app.risk_actions.infrastructure.repository import RiskAlertRepository
from app.risk_assessment.domain.model import HighRiskDetected
from app.risk_assessment.infrastructure.repository import ProjectFinancialsTranslator
from app.shared.messagebus import MessageBus


class RiskActionService:
    def __init__(self, bus: MessageBus) -> None:
        self.bus = bus
        self.policy = AlertRaisingPolicy()

    # Policy: "Når høj risiko er opdaget, så opret (eller eskalér) en risikoalarm"
    def on_high_risk(self, e: HighRiskDetected) -> None:
        def work(s, track):
            repo = RiskAlertRepository(s)
            alert = self.policy.handle_high_risk(
                existing_active=repo.active_for(e.project_id, e.risk_type.value),
                project_id=e.project_id, risk_type=e.risk_type.value, assessment_id=e.assessment_id,
                probability=e.probability, owner=ProjectFinancialsTranslator(s).project_manager(e.project_id),
            )
            repo.save(track(alert))
            audit(s, "system", "RaiseRiskAlert", "RiskAlert", alert.id, {"assessment_id": str(e.assessment_id)})
        self.bus.execute(work)

    def _load(self, s, alert_id: uuid.UUID) -> tuple[RiskAlertRepository, RiskAlert]:
        repo = RiskAlertRepository(s)
        alert = repo.get(alert_id)
        if alert is None:
            raise NotFound("Alarmen findes ikke")
        return repo, alert

    def register_action(self, alert_id: uuid.UUID, *, description: str, responsible: str,
                        due_date: date | None, user: str) -> MitigationAction:
        def work(s, track):
            repo, alert = self._load(s, alert_id)
            action = track(alert).register_action(description=description, responsible=responsible,
                                                  due_date=due_date, registered_by=user)
            repo.save(alert)
            audit(s, user, "RegisterMitigationAction", "RiskAlert", alert.id, {"action_id": str(action.id)})
            return action
        return self.bus.execute(work)

    def close(self, alert_id: uuid.UUID, *, note: str, user: str) -> RiskAlert:
        def work(s, track):
            repo, alert = self._load(s, alert_id)
            track(alert).close(closed_by=user, note=note)
            repo.save(alert)
            audit(s, user, "CloseRiskAlert", "RiskAlert", alert.id, {})
            return alert
        return self.bus.execute(work)

    def get(self, alert_id: uuid.UUID) -> RiskAlert:
        return self.bus.execute(lambda s, _: self._load(s, alert_id)[1])

    def list(self, status: str | None = None, project_id: uuid.UUID | None = None) -> list[RiskAlert]:
        return self.bus.execute(lambda s, _: RiskAlertRepository(s).list(status, project_id))
