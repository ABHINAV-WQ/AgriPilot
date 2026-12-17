"""ML-Based Crop Recommendation Inference Module (Module 6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd

from ml.preprocessing import validate_and_impute_crop_inputs
from ml.train_crop_model import train_crop_recommendation_model


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "crop_rf_model.joblib"
METRICS_PATH = MODELS_DIR / "crop_model_metrics.json"


class CropRecommender:
    """Loads RandomForest crop recommendation pipeline and predicts top-3 crops."""

    def __init__(self, model_path: Path | str | None = None) -> None:
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self._bundle: Optional[Dict[str, Any]] = None

    def ensure_loaded(self) -> Dict[str, Any]:
        if self._bundle is None:
            if not self.model_path.exists():
                train_crop_recommendation_model(out_model_path=self.model_path)
            self._bundle = joblib.load(self.model_path)
        return self._bundle

    def get_metrics(self) -> Dict[str, Any]:
        self.ensure_loaded()
        if METRICS_PATH.exists():
            return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        return {}

    def retrain(self, dataset_path: Optional[str] = None) -> Dict[str, Any]:
        metrics = train_crop_recommendation_model(dataset_path=dataset_path, out_model_path=self.model_path)
        self._bundle = joblib.load(self.model_path)
        return metrics

    def predict_top3(
        self,
        raw_inputs: Dict[str, Any],
        crop_catalog: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        bundle = self.ensure_loaded()
        cleaned, imputed = validate_and_impute_crop_inputs(raw_inputs)
        pipeline = bundle["pipeline"]
        feature_cols = bundle["feature_cols"]

        row = {col: cleaned[col] for col in feature_cols if col in cleaned}
        X_df = pd.DataFrame([row])

        probs = pipeline.predict_proba(X_df)[0]
        classes: List[str] = list(pipeline.classes_)
        ranked_idx = probs.argsort()[::-1][:3]

        suggestions: List[Dict[str, Any]] = []
        for idx in ranked_idx:
            crop_key = classes[idx]
            prob_pct = round(float(probs[idx]) * 100.0, 1)
            meta = crop_catalog.get(crop_key, {})
            suggestions.append({
                "crop_key": crop_key,
                "name_en": meta.get("name_en", crop_key.title()),
                "name_te": meta.get("name_te", crop_key.title()),
                "seasons": meta.get("seasons", cleaned.get("season", "Kharif")),
                "image_path": meta.get("image_path", ""),
                "score_pct": prob_pct,
                "summary": meta.get("summary_en", "Matched soil NPK, pH, temperature, humidity, and rainfall pattern."),
                "reason": (
                    f"Random Forest tree vote share {prob_pct:.1f}% based on N={cleaned['N']:.0f}, "
                    f"P={cleaned['P']:.0f}, K={cleaned['K']:.0f}, pH={cleaned['ph']:.1f}, "
                    f"Temp={cleaned['temperature']:.1f}°C, RH={cleaned['humidity']:.0f}%, Rain={cleaned['rainfall']:.0f} mm."
                ),
            })

        is_synth = bool(bundle.get("is_synthetic_demo", True))
        limitations = [
            "Model probability reflects Random Forest tree agreement on training feature similarity, not guaranteed yield.",
            "Does not directly measure soil depth, drainage, local pest pressure, or irrigation reliability (use Module 5 Land Suitability alongside this).",
        ]
        if is_synth:
            limitations.insert(
                0,
                "SYNTHETIC DEMONSTRATION MODEL: Trained on bundled synthetic demonstration dataset for educational/viva use. Retrain on a validated regional dataset before field decisions.",
            )
        if imputed:
            limitations.append(f"Missing inputs auto-imputed: {', '.join(imputed)}.")

        return {
            "inputs": cleaned,
            "imputed_fields": imputed,
            "is_synthetic_demo": is_synth,
            "algorithm": bundle.get("algorithm", "RandomForestClassifier"),
            "suggestions": suggestions,
            "limitations": limitations,
        }
