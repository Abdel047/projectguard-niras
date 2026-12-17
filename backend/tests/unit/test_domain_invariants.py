"""Unit tests af domæneinvarianter – kører uden database."""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.project_financials.domain.model import (
    Budget,
    Project,
    ProjectFinancialsUpdated,
    ProjectStatus,
    ProjectType,
    SnapshotFigures,
)
from app.risk_actions.domain.model import (
    AlertPriority,
    AlertRaisingPolicy,
    AlertStatus,
    RiskAlert,
    RiskAlertCreated,
)
from app.risk_assessment.domain.features import ProjectFinancialHistory, SnapshotPoint, build_features
from app.risk_assessment.domain.model import (
    HighRiskDetected,
    RiskAssessment,
    RiskLevel,
    RiskScore,
    RiskThresholds,
)
from app.risk_assessment.domain.services import traditional_eac_rule
from app.shared.domain import DomainError, Money


def make_project(**overrides) -> Project:
    args = dict(
        project_number="P-1001", name="Renovering af skole", project_type=ProjectType.BUILDINGS,
        project_manager="PM A", start_date=date(2026, 1, 1), planned_end_date=date(2026, 12, 31),
        budget=Budget(Money.dkk(5_000_000), Decimal(4000), Money.dkk(5_600_000)),
    )
    args.update(overrides)
    return Project.create(**args)


def figures(ac, etc, pc, hours) -> SnapshotFigures:
    return SnapshotFigures(Money.dkk(ac), Money.dkk(etc), Decimal(pc), Decimal(hours))


# ---- Value objects ----------------------------------------------------------

def test_money_rounds_and_rejects_mixed_currency():
    assert Money.dkk("10.005").amount == Decimal("10.01")
    with pytest.raises(DomainError):
        Money.dkk(1) + Money(Decimal(1), "EUR")


def test_budget_requires_positive_working_budget():
    with pytest.raises(DomainError):
        Budget(Money.dkk(0), Decimal(10), Money.dkk(0))
    with pytest.raises(DomainError):
        Budget(Money.dkk(100), Decimal(0), Money.dkk(0))


@pytest.mark.parametrize("p", [-0.01, 1.01])
def test_risk_score_must_be_within_0_and_1(p):
    with pytest.raises(DomainError):
        RiskScore(p)


def test_thresholds_must_be_ordered_and_classify():
    with pytest.raises(DomainError):
        RiskThresholds(medium=0.8, high=0.5)
    t = RiskThresholds(0.4, 0.7)
    assert t.classify(RiskScore(0.39)) is RiskLevel.LOW
    assert t.classify(RiskScore(0.40)) is RiskLevel.MEDIUM
    assert t.classify(RiskScore(0.70)) is RiskLevel.HIGH


# ---- Project aggregate -------------------------------------------------------

def test_project_requires_end_after_start():
    with pytest.raises(DomainError):
        make_project(planned_end_date=date(2025, 12, 31))


def test_record_snapshot_raises_event_and_derives_kpis():
    p = make_project()
    p.pull_events()
    s = p.record_snapshot(date(2026, 6, 30), figures(3_500_000, 2_200_000, 55, 2500))
    events = p.pull_events()
    assert isinstance(events[0], ProjectFinancialsUpdated) and events[0].snapshot_id == s.id
    assert s.estimate_at_completion().amount == Decimal("5700000.00")
    assert s.budget_variance(p.budget).amount == Decimal("-700000.00")
    assert round(s.cost_performance_index(p.budget), 3) == 0.786  # EV 2,75 mio / AC 3,5 mio


def test_snapshots_must_be_chronological_and_cumulative():
    p = make_project()
    p.record_snapshot(date(2026, 3, 31), figures(1_000_000, 4_000_000, 20, 800))
    with pytest.raises(DomainError):
        p.record_snapshot(date(2026, 3, 31), figures(1_100_000, 4_000_000, 22, 850))
    with pytest.raises(DomainError):
        p.record_snapshot(date(2026, 4, 30), figures(900_000, 4_000_000, 22, 850))
    with pytest.raises(DomainError):
        p.record_snapshot(date(2026, 4, 30), figures(1_100_000, 4_000_000, 22, 700))


def test_percent_complete_must_be_valid():
    with pytest.raises(DomainError):
        figures(1, 1, 101, 1)


def test_completed_project_rejects_new_snapshots_and_second_completion():
    p = make_project()
    with pytest.raises(DomainError):
        p.complete()  # intet 100 %-snapshot
    p.record_snapshot(date(2026, 12, 31), figures(5_100_000, 0, 100, 4100))
    p.complete()
    assert p.status is ProjectStatus.COMPLETED
    with pytest.raises(DomainError):
        p.complete()
    with pytest.raises(DomainError):
        p.record_snapshot(date(2027, 1, 31), figures(5_100_000, 0, 100, 4100))


# ---- Risk assessment ---------------------------------------------------------

def history(points) -> ProjectFinancialHistory:
    return ProjectFinancialHistory(
        project_id=str(uuid.uuid4()), project_type="BUILDINGS", working_budget=5_000_000,
        planned_hours=4000, start_date=date(2026, 1, 1), planned_end_date=date(2026, 12, 31),
        snapshots=tuple(SnapshotPoint(*pt) for pt in points),
    )


def test_features_use_only_known_information():
    h = history([
        (date(2026, 5, 31), 2_500_000, 2_700_000, 45, 1900),
        (date(2026, 6, 30), 3_500_000, 2_200_000, 55, 2500),
    ])
    f = build_features(h)
    assert f["budget_burn"] == 0.7
    assert f["burn_minus_progress"] == pytest.approx(0.15)
    assert f["reported_eac_ratio"] == pytest.approx(1.14)
    assert f["cpi_trend"] < 0  # CPI er faldet siden maj
    assert traditional_eac_rule(f) is True


def test_high_assessment_raises_high_risk_event():
    a = RiskAssessment.record(
        project_id=uuid.uuid4(), snapshot_id=uuid.uuid4(), score=RiskScore(0.9),
        thresholds=RiskThresholds(), model_version="test-1", features={}, factors=(),
        baseline_flag=False,
    )
    assert a.level is RiskLevel.HIGH
    assert any(isinstance(e, HighRiskDetected) for e in a.pull_events())


def test_assessment_requires_model_version():
    with pytest.raises(DomainError):
        RiskAssessment.record(
            project_id=uuid.uuid4(), snapshot_id=uuid.uuid4(), score=RiskScore(0.1),
            thresholds=RiskThresholds(), model_version="", features={}, factors=(),
            baseline_flag=False,
        )


# ---- Risk alert --------------------------------------------------------------

def new_alert(p=0.75) -> RiskAlert:
    return RiskAlert.raise_for(project_id=uuid.uuid4(), risk_type="BUDGET_OVERRUN",
                               assessment_id=uuid.uuid4(), probability=p, owner="PM A")


def test_alert_lifecycle_and_closed_alert_cannot_be_closed_again():
    a = new_alert()
    assert isinstance(a.pull_events()[0], RiskAlertCreated)
    with pytest.raises(DomainError):
        a.close(closed_by="PM A", note="ok")  # ingen handling endnu
    a.register_action(description="Gennemgå ETC", responsible="PM A", due_date=None, registered_by="PM A")
    assert a.status is AlertStatus.IN_PROGRESS
    a.close(closed_by="PM A", note="Budget genforhandlet")
    assert a.status is AlertStatus.CLOSED and a.closed_at is not None
    with pytest.raises(DomainError):
        a.close(closed_by="PM A", note="igen")
    with pytest.raises(DomainError):
        a.register_action(description="x", responsible="y", due_date=None, registered_by="z")
    assert [h.to_status for h in a.history] == [AlertStatus.OPEN, AlertStatus.IN_PROGRESS, AlertStatus.CLOSED]


def test_policy_escalates_existing_active_alert_instead_of_creating_new():
    policy = AlertRaisingPolicy()
    existing = new_alert(0.72)
    assert existing.priority is AlertPriority.HIGH
    new_assessment = uuid.uuid4()
    result = policy.handle_high_risk(
        existing_active=existing, project_id=existing.project_id, risk_type="BUDGET_OVERRUN",
        assessment_id=new_assessment, probability=0.91, owner="PM A",
    )
    assert result is existing
    assert existing.assessment_id == new_assessment
    assert existing.priority is AlertPriority.CRITICAL


@pytest.mark.parametrize(
    ("probability", "expected_priority"),
    [
        (0.8499, AlertPriority.HIGH),
        (0.85, AlertPriority.CRITICAL),
        (0.8501, AlertPriority.CRITICAL),
        (1.0, AlertPriority.CRITICAL),
    ],
)
def test_risk_alert_priority_boundaries(
    probability, expected_priority
):
    alert = new_alert(probability)
    assert alert.priority is expected_priority
