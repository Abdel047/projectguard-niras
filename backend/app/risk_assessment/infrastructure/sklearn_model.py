"""Adapter, der implementerer porten `RiskModel` med en trænet scikit-learn-pipeline."""

from __future__ import annotations

import json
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
        # Testresultater fra træningen (ml/train.py). Vises kun, hvis de hører til samme modelversion.
        self.evaluation: dict | None = None
        report = Path(path).with_name("evaluation.json")
        if report.exists():
            data = json.loads(report.read_text(encoding="utf-8"))
            if data.get("metadata", {}).get("model_version") == self.metadata["model_version"]:
                keys = ("cv_on_train", "test", "early_detection", "generated")
                self.evaluation = {k: data[k] for k in keys if k in data}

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
