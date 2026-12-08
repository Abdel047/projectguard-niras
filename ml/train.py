"""Træning og evaluering af budgetrisikomodellen.

Sammenligner tre tilgange på de syntetiske data:
  1. Traditionelle regler (baseline): rapporteret EAC > budget + 5 %, og CPI < 0,90
  2. Logistic Regression
  3. Random Forest

Metodiske valg:
- Features beregnes med `app.risk_assessment.domain.features.build_features`, den
  SAMME funktion som bruges i drift (ingen training/serving skew).
- Hvert snapshot ser kun sin egen historik (ingen data leakage fra fremtiden).
- Train/test-split og krydsvalidering er GRUPPERET PÅ PROJEKT, så snapshots fra
  samme projekt aldrig er i både trænings- og testdata.
- Det endelige snapshot (100 %) udelades, fordi resultatet her allerede er kendt.

Kør:  python ml/train.py
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.risk_assessment.domain.features import (  # noqa: E402
    CATEGORICAL_FEATURES,
    FEATURE_NAMES,
    ProjectFinancialHistory,
    SnapshotPoint,
    build_features,
)

SEED = 42
HIGH_THRESHOLD = 0.70  # samme standardgrænse som RiskThresholds.high
MODEL_VERSION = "budget-overrun-1.0.0"
DATA = ROOT / "data" / "synthetic"
REPORTS = ROOT / "ml" / "reports"
ARTIFACT = ROOT / "backend" / "app" / "risk_assessment" / "infrastructure" / "artifacts"


def build_dataset() -> pd.DataFrame:
    projects = pd.read_csv(DATA / "projects.csv", parse_dates=["start_date", "planned_end_date"])
    snaps = pd.read_csv(DATA / "snapshots.csv", parse_dates=["period_end"])
    projects = projects[projects.status == "COMPLETED"]
    rows = []
    for p in projects.itertuples():
        ps = snaps[snaps.project_ref == p.project_ref].sort_values("period_end")
        points = [
            SnapshotPoint(r.period_end.date(), r.actual_cost, r.estimate_to_complete,
                          r.percent_complete, r.actual_hours)
            for r in ps.itertuples()
        ]
        for k, pt in enumerate(points):
            if pt.percent_complete >= 100:
                continue
            hist = ProjectFinancialHistory(
                project_id=p.project_ref, project_type=p.project_type,
                working_budget=p.working_budget, planned_hours=p.planned_hours,
                start_date=p.start_date.date(), planned_end_date=p.planned_end_date.date(),
                snapshots=tuple(points[: k + 1]),
            )
            f = build_features(hist)
            f.update(project_ref=p.project_ref, snapshot_no=k + 1, n_snapshots=len(points),
                     label=int(p.overrun))
            rows.append(f)
    return pd.DataFrame(rows)


def make_models() -> dict[str, Pipeline]:
    pre_scaled = ColumnTransformer([
        ("num", StandardScaler(), list(FEATURE_NAMES)),
        ("cat", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL_FEATURES)),
    ])
    pre_raw = ColumnTransformer([
        ("num", "passthrough", list(FEATURE_NAMES)),
        ("cat", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL_FEATURES)),
    ])
    return {
        "logistic_regression": Pipeline([
            ("pre", pre_scaled),
            ("clf", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
        ]),
        "random_forest": Pipeline([
            ("pre", pre_raw),
            ("clf", RandomForestClassifier(n_estimators=300, max_depth=8, min_samples_leaf=20,
                                           class_weight="balanced", random_state=SEED, n_jobs=-1)),
        ]),
    }


def metrics(y, prob, flag) -> dict:
    tn, fp, fn, tp = confusion_matrix(y, flag, labels=[0, 1]).ravel()
    return {
        "precision": round(precision_score(y, flag, zero_division=0), 3),
        "recall": round(recall_score(y, flag, zero_division=0), 3),
        "f1": round(f1_score(y, flag, zero_division=0), 3),
        "roc_auc": round(roc_auc_score(y, prob), 3),
        "brier": round(brier_score_loss(y, np.clip(prob, 0, 1)), 3) if prob.max() <= 1 else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def early_detection(test: pd.DataFrame, flag_col: str) -> dict:
    """Hvor tidligt flages projekter, der ender med overskridelse? Og hvor mange falske alarmer?"""
    out = {}
    pos = test[test.label == 1]
    first = pos[pos[flag_col]].groupby("project_ref").agg(
        time_elapsed=("time_elapsed", "min"), percent_complete=("percent_complete", "min"),
        snapshot_no=("snapshot_no", "min"), n=("n_snapshots", "first"))
    n_pos = pos.project_ref.nunique()
    out["overrun_projects"] = int(n_pos)
    out["detected_before_completion"] = round(len(first) / n_pos, 3)
    out["median_progress_at_first_flag"] = round(float(first.percent_complete.median()), 3) if len(first) else None
    out["median_months_before_end"] = float((first.n - first.snapshot_no).median()) if len(first) else None
    for cut in (0.25, 0.50, 0.75):
        out[f"detected_by_{int(cut * 100)}pct_progress"] = round(
            float((first.percent_complete <= cut).sum()) / n_pos, 3)
    neg = test[test.label == 0]
    out["false_alarm_projects"] = round(
        neg[neg[flag_col]].project_ref.nunique() / max(1, neg.project_ref.nunique()), 3)
    return out


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "figures").mkdir(exist_ok=True)
    ARTIFACT.mkdir(parents=True, exist_ok=True)

    df = build_dataset()
    X_cols = list(FEATURE_NAMES) + list(CATEGORICAL_FEATURES)
    gss = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=SEED)
    tr_idx, te_idx = next(gss.split(df, df.label, df.project_ref))
    train, test = df.iloc[tr_idx].copy(), df.iloc[te_idx].copy()
    assert not set(train.project_ref) & set(test.project_ref), "Projektlæk mellem train og test"

    # 1) Model selection med grupperet 5-fold CV på træningsdata
    cv = GroupKFold(n_splits=5)
    cv_results = {}
    for name, model in make_models().items():
        aucs, briers = [], []
        for a, b in cv.split(train, train.label, train.project_ref):
            model.fit(train.iloc[a][X_cols], train.iloc[a].label)
            pr = model.predict_proba(train.iloc[b][X_cols])[:, 1]
            aucs.append(roc_auc_score(train.iloc[b].label, pr))
            briers.append(brier_score_loss(train.iloc[b].label, pr))
        cv_results[name] = {"roc_auc_mean": round(float(np.mean(aucs)), 3),
                            "roc_auc_std": round(float(np.std(aucs)), 3),
                            "brier_mean": round(float(np.mean(briers)), 3)}
    chosen = max(cv_results, key=lambda n: (cv_results[n]["roc_auc_mean"], -cv_results[n]["brier_mean"]))

    # 2) Endelig evaluering på det tilbageholdte testsæt
    results, fitted = {}, {}
    test["rule_eac"] = test.reported_eac_ratio > 1.05
    test["rule_cpi"] = test.cost_performance_index < 0.90
    results["rule_reported_eac"] = metrics(test.label, test.reported_eac_ratio.values, test.rule_eac)
    results["rule_cpi"] = metrics(test.label, -test.cost_performance_index.values, test.rule_cpi)
    results["rule_cpi"]["brier"] = None
    results["rule_reported_eac"]["brier"] = None
    for name, model in make_models().items():
        model.fit(train[X_cols], train.label)
        fitted[name] = model
        prob = model.predict_proba(test[X_cols])[:, 1]
        test[f"p_{name}"] = prob
        test[f"flag_{name}"] = prob >= HIGH_THRESHOLD
        results[name] = metrics(test.label, prob, test[f"flag_{name}"])
        results[name]["at_threshold_0.5"] = metrics(test.label, prob, prob >= 0.5)

    early = {"rule_reported_eac": early_detection(test, "rule_eac"),
             "rule_cpi": early_detection(test, "rule_cpi")}
    for name in fitted:
        early[name] = early_detection(test, f"flag_{name}")

    # Figurer: ROC, kalibrering
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
    for label, score in [("Regel: rapporteret EAC", test.reported_eac_ratio),
                         ("Regel: CPI", -test.cost_performance_index),
                         ("Logistic Regression", test.p_logistic_regression),
                         ("Random Forest", test.p_random_forest)]:
        fpr, tpr, _ = roc_curve(test.label, score)
        ax[0].plot(fpr, tpr, label=f"{label} (AUC {roc_auc_score(test.label, score):.2f})")
    ax[0].plot([0, 1], [0, 1], "k--", lw=0.8)
    ax[0].set(title="ROC-kurver (testsæt, snapshot-niveau)", xlabel="Falsk positiv-rate", ylabel="Sand positiv-rate")
    ax[0].legend(fontsize=8)
    for name in fitted:
        fy, fx = calibration_curve(test.label, test[f"p_{name}"], n_bins=10)
        ax[1].plot(fx, fy, marker="o", label=name)
    ax[1].plot([0, 1], [0, 1], "k--", lw=0.8)
    ax[1].set(title="Kalibrering", xlabel="Forudsagt sandsynlighed", ylabel="Observeret andel")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(REPORTS / "figures" / "roc_calibration.png", dpi=200)

    # Forklaringsgrundlag: medianer fra træningsdata som referencepunkt
    reference = {c: float(train[c].median()) for c in FEATURE_NAMES}
    reference["project_type"] = str(train.project_type.mode().iloc[0])

    metadata = {
        "model_version": MODEL_VERSION, "algorithm": chosen,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "training_data": "SYNTETISKE data (ml/generate_synthetic_data.py, seed 42) – ikke NIRAS-data",
        "target": "Endelig omkostning > Working Budget × 1,05",
        "features": X_cols, "high_threshold": HIGH_THRESHOLD,
        "sklearn_version": sklearn.__version__,
        "n_train_snapshots": len(train), "n_test_snapshots": len(test),
        "n_train_projects": train.project_ref.nunique(), "n_test_projects": test.project_ref.nunique(),
        "positive_rate": round(float(df.label.mean()), 3),
    }
    joblib.dump({"pipeline": fitted[chosen], "metadata": metadata, "reference": reference},
                ARTIFACT / "budget_overrun_model.joblib")

    report = {"metadata": metadata, "cv_on_train": cv_results, "test": results, "early_detection": early,
              "generated": date.today().isoformat()}
    (REPORTS / "evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    # Kopi ved siden af artefaktet, så API'et kan vise de faktiske testresultater for netop denne modelversion.
    (ARTIFACT / "evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"chosen": chosen, "cv": cv_results, "test": {k: {m: v for m, v in r.items() if m != "at_threshold_0.5"} for k, r in results.items()}, "early": early}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
