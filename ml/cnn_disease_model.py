"""CNN Plant Disease Detection Inference Module (Module 10).

Uses TensorFlow/Keras MobileNetV2 + OpenCV preprocessing when a trained
PlantVillage model (.keras) is available, and falls back gracefully to
OpenCV color/lesion screening (explicitly labeled as demo heuristic) when
TensorFlow or trained weights are not installed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ml.preprocessing import preprocess_leaf_image


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
CNN_MODEL_PATH = MODELS_DIR / "plant_disease_mobilenetv2.keras"
CNN_LABELS_PATH = MODELS_DIR / "plant_disease_labels.json"


class PlantDiseaseCNN:
    """Leaf image analyzer combining MobileNetV2 CNN (when available) + OpenCV diagnostics."""

    def __init__(self) -> None:
        self._model = None
        self._labels: List[str] = []
        self._tf_available = False
        self._load_if_ready()

    def _load_if_ready(self) -> None:
        try:
            import tensorflow as tf  # noqa: F401
            self._tf_available = True
        except ImportError:
            self._tf_available = False
            return

        if CNN_MODEL_PATH.exists() and CNN_LABELS_PATH.exists():
            from tensorflow import keras
            self._model = keras.models.load_model(CNN_MODEL_PATH, compile=False)
            self._labels = json.loads(CNN_LABELS_PATH.read_text(encoding="utf-8"))

    @property
    def is_cnn_ready(self) -> bool:
        return self._tf_available and self._model is not None and len(self._labels) > 0

    def status_summary(self) -> str:
        if self.is_cnn_ready:
            return "MobileNetV2 CNN Model Loaded (TensorFlow/Keras + OpenCV)"
        if not self._tf_available:
            return "OpenCV Visual Lesion Screening Mode (TensorFlow not installed & PlantVillage weights not loaded)"
        return "OpenCV Visual Lesion Screening Mode (Train MobileNetV2 via ml/train_disease_model.py to enable CNN weights)"

    def _lookup_disease_info(
        self,
        class_label: str,
        disease_catalog: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Resolve PlantVillage labels case-insensitively with alias & healthy-class fallback."""
        if class_label in disease_catalog:
            return disease_catalog[class_label]
        norm_map = {k.lower(): v for k, v in disease_catalog.items()}
        if class_label.lower() in norm_map:
            return norm_map[class_label.lower()]
        # Common PlantVillage <-> catalog aliases
        aliases = {
            "corn_(maize)___northern_leaf_blight": "maize___northern_leaf_blight",
            "corn_(maize)___healthy": "maize___healthy",
        }
        alias = aliases.get(class_label.lower())
        if alias and alias in norm_map:
            return norm_map[alias]
        # Auto-derive readable fallback metadata for any of the 38 PlantVillage classes
        parts = class_label.split("___", 1)
        crop_part = parts[0].replace("_", " ").strip()
        cond_part = (parts[1] if len(parts) > 1 else "Unknown condition").replace("_", " ").strip()
        is_healthy = 1 if "healthy" in cond_part.lower() else 0
        if is_healthy:
            return {
                "disease_name_en": f"Healthy {crop_part} Leaf",
                "disease_name_te": f"ఆరోగ్యకరమైన {crop_part} ఆకు",
                "is_healthy": 1,
                "pathogen_type": "None",
                "symptoms_en": "No obvious disease lesions detected on the leaf blade in this controlled-image class.",
                "next_steps_en": "Continue routine weekly field scouting and balanced crop nutrition.",
                "prevention_en": "Maintain clean bunds, balanced NPK, and recommended plant spacing.",
                "reference_source": "PlantVillage (CC BY-SA 3.0)",
            }
        return {
            "disease_name_en": f"{crop_part} — {cond_part}",
            "disease_name_te": f"{crop_part} — {cond_part}",
            "is_healthy": 0,
            "pathogen_type": "Suspect pathogen (confirm via KVK / lab)",
            "symptoms_en": f"Visual pattern matches PlantVillage class '{cond_part}' on {crop_part}.",
            "next_steps_en": "Inspect surrounding plants for similar symptoms and consult a local KVK or plant pathologist before applying pesticides.",
            "prevention_en": "Use certified seed/planting material, practice crop rotation, improve airflow, and avoid overhead irrigation in late afternoon.",
            "reference_source": "PlantVillage (CC BY-SA 3.0) / ICAR IPM Guidance",
        }

    def predict_leaf(
        self,
        image_path: str,
        selected_crop_key: Optional[str],
        disease_catalog: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        input_shape = self._model.input_shape[1:3] if self.is_cnn_ready else (224, 224)
        target_size = tuple(int(size) for size in input_shape)
        batch, stats = preprocess_leaf_image(image_path, target_size=target_size)
        top_predictions: List[Dict[str, Any]] = []

        if self.is_cnn_ready:
            # Keras model expects [0..255] because preprocess_input layer is inside model
            raw_batch = ((batch + 1.0) * 127.5).astype(np.float32)
            probs = self._model.predict(raw_batch, verbose=0)[0]
            ranked = np.argsort(probs)[::-1][:3]
            best_idx = int(ranked[0])
            class_label = self._labels[best_idx]
            confidence_pct = round(float(probs[best_idx]) * 100.0, 1)
            for idx in ranked:
                lbl = self._labels[int(idx)]
                top_predictions.append({
                    "class_label": lbl,
                    "confidence_pct": round(float(probs[int(idx)]) * 100.0, 1),
                })
            model_mode = "MobileNetV2 CNN (Trained)"
        else:
            class_label, confidence_pct = self._opencv_visual_screening(
                stats, selected_crop_key, disease_catalog
            )
            top_predictions.append({"class_label": class_label, "confidence_pct": confidence_pct})
            model_mode = "OpenCV Visual Screening Fallback (Demo — Not CNN Weights)"

        info = self._lookup_disease_info(class_label, disease_catalog)
        is_healthy = int(info.get("is_healthy", 0)) == 1
        crop_name = (
            class_label.split("___")[0].replace("_", " ").strip()
            if "___" in class_label
            else (selected_crop_key or "Unknown").title()
        )
        disease_name = info.get("disease_name_en", class_label.replace("___", " - ").replace("_", " "))

        screening_note = (
            "SCREENING AID ONLY: Image analysis is an initial visual screening aid. "
            "Predictions below 80% confidence or from fallback screening mode MUST be confirmed by a plant pathologist or KVK officer before applying pesticides."
        )

        return {
            "image_path": str(image_path),
            "class_label": class_label,
            "predicted_crop": crop_name,
            "predicted_disease": disease_name,
            "disease_name_te": info.get("disease_name_te", disease_name),
            "confidence_pct": confidence_pct,
            "top_predictions": top_predictions,
            "health_status": "Healthy" if is_healthy else "Diseased / Suspect",
            "is_healthy": is_healthy,
            "pathogen_type": info.get("pathogen_type", "Requires laboratory confirmation"),
            "symptoms_en": info.get("symptoms_en", "Visual color anomaly detected on leaf blade."),
            "symptoms_te": info.get("symptoms_te", ""),
            "next_steps_en": info.get("next_steps_en", "Inspect additional leaves and consult KVK."),
            "next_steps_te": info.get("next_steps_te", ""),
            "prevention_en": info.get("prevention_en", "Follow integrated pest & disease management."),
            "prevention_te": info.get("prevention_te", ""),
            "reference_source": info.get("reference_source", "PlantVillage / ICAR Extension"),
            "opencv_metrics": stats,
            "model_mode": model_mode,
            "screening_note": screening_note,
        }

    def _opencv_visual_screening(
        self,
        stats: Dict[str, float],
        crop_key: Optional[str],
        disease_catalog: Dict[str, Dict[str, Any]],
    ) -> tuple[str, float]:
        """Transparent OpenCV RGB/HSV lesion ratio screening when CNN weights are absent."""
        green = stats["green_ratio"]
        yellow = stats["yellow_ratio"]
        brown = stats["brown_ratio"]
        dark = stats["dark_ratio"]
        lesion_score = yellow + brown + dark * 0.7

        crop = (crop_key or "tomato").lower()
        crop_entries = [k for k, v in disease_catalog.items() if v.get("crop_key") == crop]
        healthy_label = next((k for k in crop_entries if int(disease_catalog[k].get("is_healthy", 0)) == 1), None)
        diseased_labels = [k for k in crop_entries if int(disease_catalog[k].get("is_healthy", 0)) == 0]

        if green >= 0.42 and lesion_score < 0.14:
            label = healthy_label or "Tomato___Healthy"
            conf = min(84.0, round(58.0 + green * 30.0, 1))
            return label, conf

        if diseased_labels:
            # Distinguish dark/water-soaked blight vs yellow/brown spot
            if dark > brown and any("Late_Blight" in k or "Bacterial" in k or "Blast" in k for k in diseased_labels):
                label = next(k for k in diseased_labels if "Late_Blight" in k or "Bacterial" in k or "Blast" in k)
            else:
                label = diseased_labels[0]
        else:
            label = "Tomato___Early_Blight" if brown >= dark else "Tomato___Late_Blight"

        conf = min(78.0, round(52.0 + lesion_score * 45.0, 1))
        return label, conf
