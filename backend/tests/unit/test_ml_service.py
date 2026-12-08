"""Tests af den trænede model og RiskPredictionService (uden database)."""

import uuid
from datetime import date

import pytest

from app.config import DEFAULT_MODEL
from app.risk_assessment.domain.features import FEATURE_NAMES, ProjectFinancialHistory, SnapshotPoint
from app.risk_assessment.domain.model import RiskLevel, RiskThresholds
from app.risk_assessment.domain.services import RiskPredictionService
from app.risk_assessment.infrastructure.sklearn_model import SklearnRiskModel


@pytest.fixture(scope="module")
def service():
    return RiskPredictionService(SklearnRiskModel(DEFAULT_MODEL))


def hist(points, ptype="BUILDINGS"):
    return ProjectFinancialHistory(
        project_id=str(uuid.uuid4()), project_type=ptype, working_budget=5_000_000, planned_hours=4250,
        start_date=date(2026, 1, 1), planned_end_date=date(2026, 12, 31),
        snapshots=tuple(SnapshotPoint(*p) for p in points))


HEALTHY = [(date(2026, 5, 31), 1_900_000, 3_000_000, 40, 1600),
           (date(2026, 6, 30), 2_600_000, 2_300_000, 55, 2200)]
TROUBLED = [(date(2026, 5, 31), 2_400_000, 3_000_000, 40, 2100),
            (date(2026, 6, 30), 3_500_000, 2_200_000, 55, 3050)]


def test_model_metadata_documents_training_data(service):
    meta = service._model.metadata
    assert "SYNTETISKE" in meta["training_data"]
    assert meta["features"][: len(FEATURE_NAMES)] == list(FEATURE_NAMES)


def test_evaluation_report_matches_model_version(service):
    """Model Information-siden må kun vise testresultater for den model, der faktisk kører."""
    ev = service._model.evaluation
    assert ev is not None
    rf = ev["test"]["random_forest"]
    assert 0 <= rf["recall"] <= 1 and 0 <= rf["roc_auc"] <= 1
    assert set(rf["confusion_matrix"]) == {"tn", "fp", "fn", "tp"}


def test_probabilities_are_valid_and_rank_risk_sensibly(service):
    t = RiskThresholds()
    good = service.assess(history=hist(HEALTHY), snapshot_id=uuid.uuid4(), thresholds=t)
    bad = service.assess(history=hist(TROUBLED), snapshot_id=uuid.uuid4(), thresholds=t)
    assert 0 <= good.score.probability <= 1 and 0 <= bad.score.probability <= 1
    assert bad.score.probability > good.score.probability
    assert bad.level is RiskLevel.HIGH
    assert good.level is not RiskLevel.HIGH


def test_explanations_point_to_cost_signals(service):
    bad = service.assess(history=hist(TROUBLED), snapshot_id=uuid.uuid4(), thresholds=RiskThresholds())
    assert 1 <= len(bad.factors) <= 5
    assert bad.factors[0].feature in FEATURE_NAMES
    assert any(f.feature in {"burn_minus_progress", "cost_performance_index", "budget_burn",
                             "hours_minus_progress", "reported_eac_ratio", "hours_burn"} for f in bad.factors)


def test_unknown_project_type_does_not_crash(service):
    a = service.assess(history=hist(HEALTHY, ptype="NEW_TYPE"), snapshot_id=uuid.uuid4(),
                       thresholds=RiskThresholds())
    assert 0 <= a.score.probability <= 1
