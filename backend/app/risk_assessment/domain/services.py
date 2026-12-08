"""Domain services i Risk Assessment-konteksten.

`RiskPredictionService` er projektets prædiktive ML-domænetjeneste. Den er en
domain service, fordi logikken (at estimere risiko ud fra et projekts historik
via en trænet model) ikke naturligt hører til ét aggregat. Selve modellen er
skjult bag porten `RiskModel`, så domænet ikke afhænger af scikit-learn
(hexagonal arkitektur / dependency inversion).
"""

from __future__ import annotations

import uuid
from typing import Protocol

from app.risk_assessment.domain.features import ProjectFinancialHistory, build_features
from app.risk_assessment.domain.model import (
    RiskAssessment,
    RiskFactor,
    RiskScore,
    RiskThresholds,
)

# Traditionel regel, som ML-modellen sammenlignes med: projektlederens egen
# rapporterede EAC overstiger budgettet med mere end tolerancen.
TRADITIONAL_EAC_TOLERANCE = 0.05


def traditional_eac_rule(features: dict) -> bool:
    """Baseline: flag, når rapporteret EAC > budget × (1 + tolerance)."""
    return float(features["reported_eac_ratio"]) > 1 + TRADITIONAL_EAC_TOLERANCE


class RiskModel(Protocol):
    """Port til en trænet model. Implementeres i infrastrukturlaget."""

    @property
    def version(self) -> str: ...

    def predict_probability(self, features: dict) -> float: ...

    def explain(self, features: dict, top_n: int = 5) -> list[RiskFactor]: ...


class RiskPredictionService:
    def __init__(self, model: RiskModel) -> None:
        self._model = model

    @property
    def model_version(self) -> str:
        return self._model.version

    def assess(
        self,
        *,
        history: ProjectFinancialHistory,
        snapshot_id: uuid.UUID,
        thresholds: RiskThresholds,
    ) -> RiskAssessment:
        features = build_features(history)
        probability = self._model.predict_probability(features)
        factors = tuple(self._model.explain(features))
        return RiskAssessment.record(
            project_id=uuid.UUID(history.project_id),
            snapshot_id=snapshot_id,
            score=RiskScore(round(probability, 4)),
            thresholds=thresholds,
            model_version=self._model.version,
            features=features,
            factors=factors,
            baseline_flag=traditional_eac_rule(features),
        )
