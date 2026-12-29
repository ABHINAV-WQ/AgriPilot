"""ML-Based Weather & Crop Disease Risk Prediction (Module 9)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.prepare_datasets import generate_synthetic_disease_risk_dataset


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
RISK_MODEL_PATH = MODELS_DIR / "disease_risk_model.joblib"
RISK_METRICS_PATH = MODELS_DIR / "disease_risk_metrics.json"
RISK_CM_PATH = MODELS_DIR / "disease_risk_confusion_matrix.png"
DEFAULT_RISK_CSV = BASE_DIR / "data" / "datasets" / "disease_risk_demo.csv"
REQUIRED_COLUMNS = (
    "temperature",
    "humidity",
    "rainfall",
    "previous_occurrence",
    "crop_key",
    "growth_stage",
    "risk_level",
)
VALID_RISK_LEVELS = {"Low", "Medium", "High"}


def compute_wetness_stress_index(temperature: float, humidity: float, rainfall: float) -> Dict[str, Any]:
    """Transparent rule-based foliar-disease weather index (supplemental screening cue)."""
    score = 0
    if humidity >= 85:
        score += 3
    elif humidity >= 75:
        score += 2
    elif humidity >= 65:
        score += 1

    if 18 <= temperature <= 30:
        score += 2
    elif 14 <= temperature <= 34:
        score += 1

    if rainfall >= 20:
        score += 2
    elif rainfall >= 5:
        score += 1

    band = "High" if score >= 6 else ("Medium" if score >= 3 else "Low")
    return {
        "index_score": score,
        "index_max": 7,
        "index_band": band,
        "note": "Simple temp/RH/rainfall favorability heuristic (non-ML cross-check; not a validated epidemiological model).",
    }


def train_disease_risk_model(dataset_path: Path | str | None = None) -> Dict[str, Any]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = Path(dataset_path) if dataset_path else DEFAULT_RISK_CSV
    if not csv_path.exists():
        if dataset_path:
            raise FileNotFoundError(f"Disease risk dataset not found: {csv_path}")
        generate_synthetic_disease_risk_dataset(out_path=csv_path)

    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset {csv_path} is missing required columns: {', '.join(missing)}.")

    df = df.dropna(subset=list(REQUIRED_COLUMNS)).copy()
    df["risk_level"] = df["risk_level"].astype(str).str.strip().str.title()
    invalid_levels = sorted(set(df["risk_level"].unique()) - VALID_RISK_LEVELS)
    if invalid_levels:
        raise ValueError(
            f"Invalid risk_level values {invalid_levels}. Expected subset of {sorted(VALID_RISK_LEVELS)}."
        )

    is_synth = bool(
        "is_synthetic_demo" in df.columns and int(pd.to_numeric(df["is_synthetic_demo"], errors="coerce").fillna(0).max()) == 1
    ) or ("demo" in csv_path.name.lower())

    num_cols = ["temperature", "humidity", "rainfall", "previous_occurrence"]
    cat_cols = ["crop_key", "growth_stage"]
    X = df[num_cols + cat_cols]
    y = df["risk_level"].astype(str)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, random_state=42, stratify=y)

    pre = ColumnTransformer([
        ("num", StandardScaler(), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
    ])
    clf = RandomForestClassifier(n_estimators=80, max_depth=9, min_samples_leaf=3, random_state=42, n_jobs=-1)
    pipe = Pipeline([("pre", pre), ("clf", clf)])
    pipe.fit(X_train, y_train)

    y_pred = pipe.predict(X_test)
    classes = sorted(pipe.classes_)
    acc = float(accuracy_score(y_test, y_pred))
    f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
    f1_macro = float(f1_score(y_test, y_pred, average="macro", zero_division=0))

    cv_splits = min(5, int(y.value_counts().min()))
    cv_metrics: Dict[str, Any] = {}
    if cv_splits >= 2:
        skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
        cv_pipe = Pipeline([("pre", pre), ("clf", clf)])
        cv_res = cross_validate(cv_pipe, X, y, cv=skf, scoring=["accuracy", "f1_macro"], n_jobs=1)
        cv_metrics = {
            "n_splits": cv_splits,
            "accuracy_mean": round(float(np.mean(cv_res["test_accuracy"])), 4),
            "accuracy_std": round(float(np.std(cv_res["test_accuracy"])), 4),
            "f1_macro_mean": round(float(np.mean(cv_res["test_f1_macro"])), 4),
            "f1_macro_std": round(float(np.std(cv_res["test_f1_macro"])), 4),
        }

    # Confusion matrix PNG
    cm_labels = [lbl for lbl in ("Low", "Medium", "High") if lbl in classes]
    cm = confusion_matrix(y_test, y_pred, labels=cm_labels)
    fig, ax = plt.subplots(figsize=(5.2, 4.2), dpi=120)
    im = ax.imshow(cm, interpolation="nearest", cmap="YlOrRd")
    ax.figure.colorbar(im, ax=ax)
    ax.set(
        xticks=np.arange(len(cm_labels)),
        yticks=np.arange(len(cm_labels)),
        xticklabels=cm_labels,
        yticklabels=cm_labels,
        xlabel="Predicted Risk",
        ylabel="True Risk",
        title=(
            f"Disease Risk Confusion Matrix (Acc: {acc*100:.1f}%)\n"
            + ("[SYNTHETIC DEMO DATA]" if is_synth else "[SUPPLIED OBSERVED DATASET]")
        ),
    )
    thresh = cm.max() / 2.0 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="white" if cm[i, j] > thresh else "black")
    fig.tight_layout()
    fig.savefig(RISK_CM_PATH)
    plt.close(fig)

    bundle = {
        "pipeline": pipe,
        "is_synthetic_demo": is_synth,
        "dataset_file": csv_path.name,
        "algorithm": "RandomForestClassifier (Scikit-learn)",
    }
    joblib.dump(bundle, RISK_MODEL_PATH, compress=9)

    metrics = {
        "algorithm": "RandomForestClassifier",
        "dataset_file": csv_path.name,
        "is_synthetic_demo": is_synth,
        "validation_scope": (
            "Synthetic demonstration data — NOT observed regional disease records."
            if is_synth
            else "Trained on supplied CSV; confirm field accuracy with local KVK/epidemiological surveillance."
        ),
        "total_samples": int(len(df)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "accuracy": round(acc, 4),
        "f1_weighted": round(f1, 4),
        "f1_macro": round(f1_macro, 4),
        "cross_validation": cv_metrics,
        "classification_report": classification_report(y_test, y_pred, output_dict=True, zero_division=0),
        "confusion_matrix_path": f"models/{RISK_CM_PATH.name}",
    }
    RISK_METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


class DiseaseRiskPredictor:
    """Predicts Low / Medium / High weather-driven disease risk."""

    def __init__(self) -> None:
        self._bundle: Optional[Dict[str, Any]] = None

    def ensure_loaded(self) -> Dict[str, Any]:
        if self._bundle is None:
            if not RISK_MODEL_PATH.exists():
                train_disease_risk_model()
            self._bundle = joblib.load(RISK_MODEL_PATH)
        return self._bundle

    def predict_risk(
        self,
        crop_key: str,
        temperature: float,
        humidity: float,
        rainfall: float,
        growth_stage: str,
        previous_occurrence: bool,
        crop_diseases: List[Dict[str, Any]],
        data_source: str,
    ) -> Dict[str, Any]:
        bundle = self.ensure_loaded()
        pipe = bundle["pipeline"]

        X = pd.DataFrame([{
            "temperature": float(temperature),
            "humidity": float(humidity),
            "rainfall": float(rainfall),
            "previous_occurrence": int(previous_occurrence),
            "crop_key": crop_key,
            "growth_stage": growth_stage,
        }])

        probs = pipe.predict_proba(X)[0]
        classes = list(pipe.classes_)
        best_idx = int(np.argmax(probs))
        risk_level = classes[best_idx]
        confidence_pct = round(float(probs[best_idx]) * 100.0, 1)

        factors: List[str] = []
        if humidity >= 80:
            factors.append(f"High relative humidity ({humidity:.0f}%) promotes fungal/bacterial spore germination.")
        elif humidity >= 70:
            factors.append(f"Moderate-high humidity ({humidity:.0f}%) increases leaf wetness duration.")
        else:
            factors.append(f"Moderate/low humidity ({humidity:.0f}%) limits foliar spore buildup.")

        if rainfall >= 20:
            factors.append(f"Significant rainfall ({rainfall:.1f} mm) causes splash dispersal of pathogens.")
        elif rainfall >= 5:
            factors.append(f"Light rainfall ({rainfall:.1f} mm) adds canopy moisture.")

        if 18 <= temperature <= 30:
            factors.append(f"Warm temperature ({temperature:.1f}°C) lies within active infection window (18-30°C).")
        else:
            factors.append(f"Temperature ({temperature:.1f}°C) is outside peak fungal infection band.")

        if previous_occurrence:
            factors.append("Previous disease occurrence reported — carryover inoculum risk present.")

        if growth_stage in ("Vegetative", "Flowering"):
            factors.append(f"Active {growth_stage} canopy increases microclimate humidity.")

        possible_diseases: List[str] = []
        preventive_actions: List[str] = []
        for d in crop_diseases:
            if int(d.get("is_healthy", 0)) == 0:
                possible_diseases.append(f"{d['disease_name_en']} ({d['pathogen_type']})")
                preventive_actions.append(d["prevention_en"])

        if not possible_diseases:
            possible_diseases = [f"Foliar fungal/bacterial blights common in {crop_key.title()} under humid weather"]
            preventive_actions = [
                "Scout 20 plants weekly across field diagonals.",
                "Ensure good field drainage and avoid excess nitrogen top-dressing.",
                "Use AgriPilot CNN Leaf Scanner if visual spots appear; consult KVK before spraying.",
            ]

        is_synth = bool(bundle.get("is_synthetic_demo", True))
        wetness_index = compute_wetness_stress_index(temperature, humidity, rainfall)
        model_note = (
            "Weather-based risk screening only — NOT a confirmed disease diagnosis. "
            + (
                "Model trained on synthetic demonstration risk dataset; replace with local epidemiological records for field deployment."
                if is_synth else "Trained on supplied disease risk dataset; validate with local KVK records."
            )
        )

        return {
            "crop_key": crop_key,
            "temperature_c": float(temperature),
            "humidity_pct": float(humidity),
            "rainfall_mm": float(rainfall),
            "growth_stage": growth_stage,
            "previous_occurrence": int(previous_occurrence),
            "risk_level": risk_level,
            "confidence_pct": confidence_pct,
            "probabilities": {c: round(float(p) * 100.0, 1) for c, p in zip(classes, probs)},
            "wetness_index": wetness_index,
            "contributing_factors": factors,
            "possible_diseases": possible_diseases,
            "preventive_actions": list(dict.fromkeys(preventive_actions)),
            "data_source": data_source,
            "model_note": model_note,
            "is_synthetic_demo": is_synth,
        }

    def retrain(self, dataset_path: Optional[str] = None) -> Dict[str, Any]:
        metrics = train_disease_risk_model(dataset_path=dataset_path)
        self._bundle = joblib.load(RISK_MODEL_PATH)
        return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train AgriPilot Disease Risk Model")
    parser.add_argument("--dataset", type=str, default=None, help="Path to observed disease risk CSV")
    args = parser.parse_args()
    res = train_disease_risk_model(args.dataset)
    print(
        f"Saved disease risk model | Accuracy={res['accuracy']*100:.2f}% | "
        f"Macro F1={res['f1_macro']*100:.2f}% | SyntheticDemo={res['is_synthetic_demo']}"
    )
