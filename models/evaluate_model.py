"""
models/evaluate_model.py
=========================
Standalone evaluation report for the behaviour prediction model:
  • test-set accuracy per target (same split as training)
  • feature importances per target, so predictions are explainable
    rather than a black box

Usage:
    python models/evaluate_model.py

Writes a human-readable report to models/EVALUATION.md and prints it
to stdout.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

from models.behaviour_predictor import (
    BehaviourPredictor,
    TARGETS,
    ENGAGEMENT_MAP,
    LOCATION_TIER_MAP,
    TRAIN_PATH,
)


def run_evaluation(data_path: str = TRAIN_PATH) -> str:
    predictor = BehaviourPredictor()
    df = pd.read_csv(data_path)

    if "engagement_score" not in df.columns and "engagement" in df.columns:
        df["engagement_score"] = df["engagement"].str.lower().map(ENGAGEMENT_MAP).fillna(2)
    if "location_tier_num" not in df.columns and "location_tier" in df.columns:
        df["location_tier_num"] = df["location_tier"].map(LOCATION_TIER_MAP).fillna(2)

    X = df[predictor.feature_names].values
    X_scaled = predictor.scaler.fit_transform(X)

    lines = ["# Model Evaluation Report", ""]
    lines.append(f"Training rows: **{len(df)}**  |  Features: `{', '.join(predictor.feature_names)}`")
    lines.append("")

    for target in TARGETS:
        from sklearn.preprocessing import LabelEncoder
        from sklearn.ensemble import RandomForestClassifier

        le = LabelEncoder()
        y = le.fit_transform(df[target].astype(str))
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42
        )
        clf = RandomForestClassifier(
            n_estimators=100, max_depth=6, random_state=42, class_weight="balanced"
        )
        clf.fit(X_train, y_train)
        y_pred = clf.predict(X_test)
        acc = accuracy_score(y_test, y_pred)

        lines.append(f"## `{target}`")
        lines.append(f"- Test-set accuracy (20% holdout, `random_state=42`): **{acc:.1%}**")
        lines.append(f"- Classes: {list(le.classes_)}")
        lines.append("")
        lines.append("**Feature importance:**")
        lines.append("")
        importances = sorted(
            zip(predictor.feature_names, clf.feature_importances_),
            key=lambda x: -x[1],
        )
        for name, score in importances:
            bar = "█" * max(1, int(score * 40))
            lines.append(f"  - `{name:<24}` {bar} {score:.1%}")
        lines.append("")
        lines.append("<details><summary>Per-class precision/recall</summary>")
        lines.append("")
        lines.append("```")
        lines.append(
            classification_report(y_test, y_pred, target_names=[str(c) for c in le.classes_], zero_division=0)
        )
        lines.append("```")
        lines.append("</details>")
        lines.append("")

    report = "\n".join(lines)
    out_path = os.path.join(os.path.dirname(__file__), "EVALUATION.md")
    with open(out_path, "w") as f:
        f.write(report)
    return report


if __name__ == "__main__":
    print(run_evaluation())
    print(f"\n✅ Report written to models/EVALUATION.md")
