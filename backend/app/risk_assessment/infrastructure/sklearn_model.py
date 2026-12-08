"""Adapter, der implementerer porten `RiskModel` med en trænet scikit-learn-pipeline."""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd

from app.risk_assessment.domain.features import CATEGORICAL_FEATURES, FEATURE_NAMES
from app.risk_assessment.domain.model import RiskFactor


class SklearnRiskModel:
    def __init__(self, path: Path) -> None:
        if not Path(path).exists():
            raise FileNotFoundError(f"Modelfil mangler: {path}. Kør 'python ml/train.py'.")
        bundle = joblib.load(path)
        self._pipeline = bundle["pipeline"]
        self.metadata: dict = bundle["metadata"]
        self._reference: dict = bundle["reference"]
        self._columns = list(FEATURE_NAMES) + list(CATEGORICAL_FEATURES)

    @property
    def version(self) -> str:
        return self.metadata["model_version"]

    def _predict(self, rows: list[dict]) -> list[float]:
        frame = pd.DataFrame(rows)[self._columns]
        return self._pipeline.predict_proba(frame)[:, 1].tolist()

    def predict_probability(self, features: dict) -> float:
        return float(self._predict([features])[0])

    def explain(self, features: dict, top_n: int = 5) -> list[RiskFactor]:
        """Lokal, modeluafhængig forklaring: hvor meget falder/stiger sandsynligheden,
        hvis én feature sættes til sin median fra træningsdata? Simpel og forståelig,
        men ikke lige så præcis som fx SHAP (se rapportens afsnit om explainability)."""
        base = self.predict_probability(features)
        variants = []
        for name in FEATURE_NAMES:
            v = dict(features)
            v[name] = self._reference[name]
            variants.append(v)
        probs = self._predict(variants)
        factors = [
            RiskFactor(feature=n, value=float(features[n]), contribution=round((base - p) * 100, 1))
            for n, p in zip(FEATURE_NAMES, probs, strict=True)
        ]
        factors.sort(key=lambda f: abs(f.contribution), reverse=True)
        return factors[:top_n]
