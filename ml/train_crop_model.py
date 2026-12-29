"""Train and evaluate the ML Crop Recommendation model (Random Forest).

Supports both real CSV datasets (e.g., Kaggle Crop Recommendation with N, P, K,
temperature, humidity, ph, rainfall, label) and the bundled clearly-labeled
synthetic demonstration dataset.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.prepare_datasets import generate_synthetic_crop_dataset, write_dataset_manifest


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
DEFAULT_DEMO_CSV = BASE_DIR / "data" / "datasets" / "crop_recommendation_demo.csv"


def train_crop_recommendation_model(
    dataset_path: Path | str | None = None,
    out_model_path: Path | str | None = None,
) -> Dict[str, Any]:
    """Train RandomForest pipeline, evaluate on held-out test split, and save artifacts."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = Path(dataset_path) if dataset_path else DEFAULT_DEMO_CSV
    if not csv_path.exists():
        generate_synthetic_crop_dataset(out_path=csv_path)
        write_dataset_manifest()

    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]

    numeric_features = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
    for col in numeric_features + ["label"]:
        if col not in df.columns:
            raise ValueError(f"Dataset {csv_path} is missing required column '{col}'.")

    has_season = "season" in df.columns
    is_synthetic = bool(
        "is_synthetic_demo" in df.columns and int(df["is_synthetic_demo"].max()) == 1
    ) or ("demo" in csv_path.name.lower())

    df = df.dropna(subset=numeric_features + ["label"]).copy()
    df["label"] = df["label"].astype(str).str.strip().str.lower()

    feature_cols = list(numeric_features)
    transformers = [("num", StandardScaler(), numeric_features)]
    if has_season:
        df["season"] = df["season"].fillna("Kharif").astype(str).str.strip()
        feature_cols.append("season")
        transformers.append(
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["season"])
        )

    X = df[feature_cols]
    y = df["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    preprocessor = ColumnTransformer(transformers=transformers)
    clf = RandomForestClassifier(
        n_estimators=60,
        max_depth=10,
        min_samples_split=4,
        random_state=42,
        n_jobs=-1,
    )
    pipeline = Pipeline([("preprocessor", preprocessor), ("classifier", clf)])
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    classes: List[str] = list(pipeline.classes_)

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
    rec = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))

    # 5-fold stratified cross-validation (still same-dataset internal validation, not regional)
    cv_splits = min(5, int(y.value_counts().min()))
    cv_metrics: Dict[str, Any] = {}
    if cv_splits >= 2:
        skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
        cv_pipe = Pipeline([("preprocessor", preprocessor), ("classifier", clf)])
        cv_res = cross_validate(
            cv_pipe,
            X,
            y,
            cv=skf,
            scoring=["accuracy", "f1_macro"],
            n_jobs=1,
        )
        cv_metrics = {
            "n_splits": cv_splits,
            "accuracy_mean": round(float(np.mean(cv_res["test_accuracy"])), 4),
            "accuracy_std": round(float(np.std(cv_res["test_accuracy"])), 4),
            "f1_macro_mean": round(float(np.mean(cv_res["test_f1_macro"])), 4),
            "f1_macro_std": round(float(np.std(cv_res["test_f1_macro"])), 4),
        }

    # Measurement-noise robustness check (simulates field soil/weather variance)
    rng = np.random.default_rng(42)
    noise_robustness: Dict[str, float] = {}
    feat_stds = {col: float(X_train[col].std() or 1.0) for col in numeric_features}
    for noise_level in (0.05, 0.10, 0.20, 0.35):
        X_noisy = X_test.copy()
        for col in numeric_features:
            X_noisy[col] = X_noisy[col] + rng.normal(0.0, feat_stds[col] * noise_level, size=len(X_noisy))
        noisy_pred = pipeline.predict(X_noisy)
        noise_robustness[f"sigma_{int(noise_level * 100)}pct"] = round(float(accuracy_score(y_test, noisy_pred)), 4)

    # Feature importances from fitted Random Forest
    rf_fitted = pipeline.named_steps["classifier"]
    feature_names = list(pipeline.named_steps["preprocessor"].get_feature_names_out())
    raw_imp = rf_fitted.feature_importances_
    feature_importances = sorted(
        [
            {"feature": name.replace("num__", "").replace("cat__", ""), "importance": round(float(val), 4)}
            for name, val in zip(feature_names, raw_imp)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )

    is_kaggle_benchmark = "crop_recommendation_real" in csv_path.name.lower()
    validation_scope = (
        "Internal random split & 5-fold CV on synthetic demonstration CSV — NOT field validation."
        if is_synthetic
        else (
            "Internal random split & 5-fold CV on Kaggle educational benchmark (2,200 rows, no district/year metadata). "
            "High accuracy reflects separable benchmark clusters, NOT verified accuracy on a specific local farm."
            if is_kaggle_benchmark
            else "Internal random split & 5-fold CV on user-supplied CSV. Validate with local regional field trials before advisory use."
        )
    )

    # Save confusion matrix figure
    cm = confusion_matrix(y_test, y_pred, labels=classes)
    cm_path = MODELS_DIR / "crop_confusion_matrix.png"
    fig, ax = plt.subplots(figsize=(7.5, 5.8), dpi=130)
    im = ax.imshow(cm, interpolation="nearest", cmap="YlGn")
    ax.figure.colorbar(im, ax=ax)
    ax.set(
        xticks=np.arange(len(classes)),
        yticks=np.arange(len(classes)),
        xticklabels=[c.title() for c in classes],
        yticklabels=[c.title() for c in classes],
        ylabel="True Crop",
        xlabel="Predicted Crop",
        title=(
            f"Crop Recommendation Confusion Matrix (Test Acc: {acc*100:.1f}%)\n"
            + ("[SYNTHETIC DEMO DATA]" if is_synthetic else "[REAL DATASET]")
        ),
    )
    plt.setp(ax.get_xticklabels(), rotation=35, ha="right")
    thresh = cm.max() / 2.0 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, format(cm[i, j], "d"),
                ha="center", va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=8,
            )
    fig.tight_layout()
    fig.savefig(cm_path)
    plt.close(fig)

    model_path = Path(out_model_path) if out_model_path else (MODELS_DIR / "crop_rf_model.joblib")
    bundle = {
        "pipeline": pipeline,
        "feature_cols": feature_cols,
        "has_season": has_season,
        "classes": classes,
        "is_synthetic_demo": is_synthetic,
        "dataset_path": str(csv_path),
        "algorithm": "RandomForestClassifier (Scikit-learn)",
    }
    joblib.dump(bundle, model_path, compress=9)

    metrics = {
        "algorithm": "RandomForestClassifier",
        "dataset_file": csv_path.name,
        "is_synthetic_demo": is_synthetic,
        "is_regional_validated": False,
        "validation_scope": validation_scope,
        "total_samples": int(len(df)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "num_classes": len(classes),
        "classes": classes,
        "accuracy": round(acc, 4),
        "precision_weighted": round(prec, 4),
        "recall_weighted": round(rec, 4),
        "f1_weighted": round(f1, 4),
        "cross_validation": cv_metrics,
        "noise_robustness": noise_robustness,
        "feature_importances": feature_importances,
        "confusion_matrix_path": f"models/{cm_path.name}",
        "model_path": model_path.name,
        "classification_report": classification_report(y_test, y_pred, output_dict=True, zero_division=0),
    }
    metrics_path = MODELS_DIR / "crop_model_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train AgriPilot Crop Recommendation Model")
    parser.add_argument("--dataset", type=str, default=None, help="Path to crop CSV dataset")
    args = parser.parse_args()
    res = train_crop_recommendation_model(args.dataset)
    print(f"Model saved to {res['model_path']} | Accuracy={res['accuracy']*100:.2f}% | SyntheticDemo={res['is_synthetic_demo']}")
