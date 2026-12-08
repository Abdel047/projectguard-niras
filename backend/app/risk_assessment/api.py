"""REST-endpoints for Project Risk Assessment."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.identity.security import ADMIN, READ, WRITE_FINANCIALS, CurrentUser
from app.risk_assessment.domain.model import RiskAssessment, RiskThresholds

router = APIRouter(prefix="/api", tags=["Project Risk Assessment"])


class FactorOut(BaseModel):
    feature: str
    value: float
    contribution: float


class AssessmentOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    snapshot_id: uuid.UUID
    risk_type: str
    probability: float
    risk_level: str
    model_version: str
    baseline_flag: bool
    assessed_at: datetime
    factors: list[FactorOut]
    features: dict


class AssessIn(BaseModel):
    snapshot_id: uuid.UUID


class ThresholdsIO(BaseModel):
    medium: float = Field(gt=0, lt=1)
    high: float = Field(gt=0, lt=1)


def out(a: RiskAssessment) -> AssessmentOut:
    return AssessmentOut(
        id=a.id, project_id=a.project_id, snapshot_id=a.snapshot_id, risk_type=a.risk_type.value,
        probability=a.score.probability, risk_level=a.level.value, model_version=a.model_version,
        baseline_flag=a.baseline_flag, assessed_at=a.assessed_at,
        factors=[FactorOut(**f.__dict__) for f in a.factors], features=a.features,
    )


@router.get("/risk-assessments", response_model=list[AssessmentOut])
def list_assessments(request: Request, project_id: uuid.UUID | None = None, level: str | None = None,
                     _: CurrentUser = Depends(READ)):
    return [out(a) for a in request.app.state.risk.list(project_id, level)]


@router.get("/risk-assessments/{assessment_id}", response_model=AssessmentOut)
def get_assessment(assessment_id: uuid.UUID, request: Request, _: CurrentUser = Depends(READ)):
    return out(request.app.state.risk.get(assessment_id))


@router.post("/projects/{project_id}/risk-assessments", response_model=AssessmentOut,
             status_code=status.HTTP_201_CREATED)
def assess(project_id: uuid.UUID, body: AssessIn, request: Request, user: CurrentUser = Depends(WRITE_FINANCIALS)):
    """Kør (eller genkør) en vurdering manuelt. Idempotent pr. snapshot og modelversion."""
    return out(request.app.state.risk.assess(project_id, body.snapshot_id, user.username))


@router.get("/settings/risk-thresholds", response_model=ThresholdsIO)
def get_thresholds(request: Request, _: CurrentUser = Depends(READ)):
    t = request.app.state.risk.thresholds()
    return ThresholdsIO(medium=t.medium, high=t.high)


@router.put("/settings/risk-thresholds", response_model=ThresholdsIO)
def put_thresholds(body: ThresholdsIO, request: Request, user: CurrentUser = Depends(ADMIN)):
    t = request.app.state.risk.update_thresholds(RiskThresholds(body.medium, body.high), user.username)
    return ThresholdsIO(medium=t.medium, high=t.high)


@router.get("/model-info")
def model_info(request: Request, _: CurrentUser = Depends(READ)):
    model = request.app.state.model
    return {**model.metadata, "evaluation": getattr(model, "evaluation", None)}
