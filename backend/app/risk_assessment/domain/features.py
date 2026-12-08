"""Feature engineering for budgetrisiko – ÉN fælles definition for træning og drift.

Funktionerne er rene (ingen I/O) og bruger kun oplysninger, der er kendt på
prognosetidspunktet: snapshots til og med det aktuelle snapshot. Det forhindrer
data leakage og sikrer, at modellen i drift ser præcis de samme features som
under træningen (ingen training/serving skew).

Inputtet er en `ProjectFinancialHistory` – en read model, som Risk Assessment-
konteksten får oversat fra Project Financial Management via et Anti-Corruption
Layer. Konteksten kender derfor ikke `Project`-aggregatet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

FEATURE_NAMES: tuple[str, ...] = (
    "budget_burn",  # Actual Cost / Working Budget
    "percent_complete",  # færdiggørelsesgrad 0–1
    "burn_minus_progress",  # budgetforbrug minus fremdrift
    "cost_performance_index",  # EV / AC
    "reported_eac_ratio",  # (AC + ETC) / Working Budget – projektlederens egen prognose
    "hours_burn",  # faktiske timer / planlagte timer
    "hours_minus_progress",
    "time_elapsed",  # forløbet tid / planlagt varighed
    "schedule_gap",  # fremdrift minus forløbet tid (negativ = bagud)
    "cpi_trend",  # ændring i CPI siden forrige snapshot
    "eac_trend",  # ændring i rapporteret EAC-ratio siden forrige snapshot
    "cost_velocity",  # budgetforbrug i seneste periode i forhold til gennemsnittet
    "log_budget",  # projektstørrelse
)
CATEGORICAL_FEATURES: tuple[str, ...] = ("project_type",)


@dataclass(frozen=True)
class SnapshotPoint:
    period_end: date
    actual_cost: float
    estimate_to_complete: float
    percent_complete: float  # 0–100
    actual_hours: float


@dataclass(frozen=True)
class ProjectFinancialHistory:
    project_id: str
    project_type: str
    working_budget: float
    planned_hours: float
    start_date: date
    planned_end_date: date
    snapshots: tuple[SnapshotPoint, ...]  # sorteret stigende, til og med prognosetidspunktet


def _cpi(budget: float, s: SnapshotPoint) -> float:
    if s.actual_cost <= 0:
        return 1.0
    return min(3.0, budget * s.percent_complete / 100 / s.actual_cost)


def _eac_ratio(budget: float, s: SnapshotPoint) -> float:
    return (s.actual_cost + s.estimate_to_complete) / budget


def build_features(history: ProjectFinancialHistory) -> dict[str, float | str]:
    """Beregn feature-vektoren for det SENESTE snapshot i historikken."""
    if not history.snapshots:
        raise ValueError("Der kræves mindst ét snapshot for at beregne features")
    budget = history.working_budget
    cur = history.snapshots[-1]
    prev = history.snapshots[-2] if len(history.snapshots) > 1 else None

    burn = cur.actual_cost / budget
    progress = cur.percent_complete / 100
    hours_burn = cur.actual_hours / history.planned_hours if history.planned_hours else 0.0
    duration = max(1, (history.planned_end_date - history.start_date).days)
    elapsed = max(0, (cur.period_end - history.start_date).days) / duration
    cpi = _cpi(budget, cur)
    eac = _eac_ratio(budget, cur)

    if prev is not None:
        cpi_trend = cpi - _cpi(budget, prev)
        eac_trend = eac - _eac_ratio(budget, prev)
        last_period_burn = (cur.actual_cost - prev.actual_cost) / budget
        avg_burn = burn / len(history.snapshots)
        cost_velocity = last_period_burn / avg_burn if avg_burn > 0 else 1.0
    else:
        cpi_trend = 0.0
        eac_trend = 0.0
        cost_velocity = 1.0

    return {
        "budget_burn": round(burn, 6),
        "percent_complete": round(progress, 6),
        "burn_minus_progress": round(burn - progress, 6),
        "cost_performance_index": round(cpi, 6),
        "reported_eac_ratio": round(eac, 6),
        "hours_burn": round(hours_burn, 6),
        "hours_minus_progress": round(hours_burn - progress, 6),
        "time_elapsed": round(elapsed, 6),
        "schedule_gap": round(progress - elapsed, 6),
        "cpi_trend": round(cpi_trend, 6),
        "eac_trend": round(eac_trend, 6),
        "cost_velocity": round(min(cost_velocity, 5.0), 6),
        "log_budget": round(math.log10(budget), 6),
        "project_type": history.project_type,
    }
