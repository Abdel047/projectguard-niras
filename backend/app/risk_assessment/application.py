"""Application services og politik for Project Risk Assessment."""

from __future__ import annotations

import logging
import uuid

from app.identity.audit import audit
from app.project_financials.application import NotFound
from app.project_financials.domain.model import ProjectFinancialsUpdated
from app.risk_assessment.domain.model import RiskAssessment, RiskThresholds
from app.risk_assessment.domain.services import RiskPredictionService
from app.risk_assessment.infrastructure.repository import (
    ProjectFinancialsTranslator,
    RiskAssessmentRepository,
    RiskSettingsRepository,
)
from app.shared.messagebus import MessageBus

log = logging.getLogger("projectguard.risk")


class RiskAssessmentService:
    def __init__(self, bus: MessageBus, predictor: RiskPredictionService) -> None:
        self.bus = bus
        self.predictor = predictor

    # Policy: "Når projektets økonomi er opdateret, så vurdér risikoen"
    def on_financials_updated(self, e: ProjectFinancialsUpdated) -> None:
        a = self.assess(e.project_id, e.snapshot_id, user="system")
        log.info("Risiko vurderet", extra={"project_id": str(e.project_id), "level": a.level.value,
                                            "probability": a.score.probability})

    def assess(self, project_id: uuid.UUID, snapshot_id: uuid.UUID, user: str) -> RiskAssessment:
        """Command: AssessProjectRisk. Idempotent – samme snapshot og modelversion giver samme vurdering."""
        def work(s, track):
            repo = RiskAssessmentRepository(s)
            existing = repo.find_for_snapshot(snapshot_id, self.predictor.model_version)
            if existing is not None:
                return existing
            history = ProjectFinancialsTranslator(s).history_until(project_id, snapshot_id)
            if history is None:
                raise NotFound("Snapshot findes ikke for projektet")
            a = self.predictor.assess(history=history, snapshot_id=snapshot_id,
                                      thresholds=RiskSettingsRepository(s).get())
            repo.add(track(a))
            audit(s, user, "AssessProjectRisk", "RiskAssessment", a.id,
                  {"probability": a.score.probability, "level": a.level.value})
            return a
        return self.bus.execute(work)

    def list(self, project_id: uuid.UUID | None = None, level: str | None = None) -> list[RiskAssessment]:
        return self.bus.execute(lambda s, _: RiskAssessmentRepository(s).list(project_id, level))

    def get(self, assessment_id: uuid.UUID) -> RiskAssessment:
        a = self.bus.execute(lambda s, _: RiskAssessmentRepository(s).get(assessment_id))
        if a is None:
            raise NotFound("Vurderingen findes ikke")
        return a

    def thresholds(self) -> RiskThresholds:
        return self.bus.execute(lambda s, _: RiskSettingsRepository(s).get())

    def update_thresholds(self, t: RiskThresholds, user: str) -> RiskThresholds:
        def work(s, _):
            RiskSettingsRepository(s).save(t, user)
            audit(s, user, "UpdateRiskThresholds", "RiskSettings", 1, {"medium": t.medium, "high": t.high})
            return t
        return self.bus.execute(work)
