"""Dataset Preparation & Labeling Utilities.

Generates clearly labeled SYNTHETIC demonstration datasets for offline training
and testing, and documents exact instructions for replacing them with real
validated datasets (e.g., Kaggle Crop Recommendation & PlantVillage).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = BASE_DIR / "data" / "datasets"


# Agronomically realistic synthetic distributions per crop (strictly for demo/educational use)
CROP_DEMO_PROFILES: Dict[str, Dict[str, Tuple[float, float, float, float]]] = {
    # crop: {feature: (mean, std, min, max)}
    "rice": {
        "N": (95, 18, 60, 140), "P": (48, 10, 28, 70), "K": (42, 8, 25, 65),
        "temperature": (26.5, 3.2, 20, 36), "humidity": (82, 5.5, 70, 96),
        "ph": (6.3, 0.55, 5.0, 7.8), "rainfall": (1450, 280, 950, 2400),
    },
    "maize": {
        "N": (110, 22, 65, 165), "P": (52, 12, 30, 80), "K": (45, 10, 25, 75),
        "temperature": (24.5, 3.5, 18, 34), "humidity": (66, 8.0, 48, 82),
        "ph": (6.4, 0.50, 5.5, 7.6), "rainfall": (780, 160, 480, 1150),
    },
    "cotton": {
        "N": (115, 20, 70, 160), "P": (50, 10, 30, 75), "K": (50, 12, 25, 80),
        "temperature": (29.5, 3.2, 22, 38), "humidity": (62, 8.5, 45, 78),
        "ph": (7.2, 0.60, 6.0, 8.4), "rainfall": (820, 170, 550, 1200),
    },
    "groundnut": {
        "N": (28, 8, 12, 50), "P": (42, 9, 24, 65), "K": (45, 10, 25, 70),
        "temperature": (28.0, 2.8, 22, 35), "humidity": (64, 7.5, 48, 80),
        "ph": (6.4, 0.45, 5.6, 7.5), "rainfall": (680, 130, 450, 980),
    },
    "chickpea": {
        "N": (25, 8, 10, 48), "P": (58, 11, 35, 85), "K": (30, 8, 15, 50),
        "temperature": (20.5, 2.8, 14, 28), "humidity": (48, 9.0, 28, 68),
        "ph": (7.0, 0.55, 5.8, 8.2), "rainfall": (480, 95, 300, 720),
    },
    "chilli": {
        "N": (125, 20, 80, 170), "P": (55, 11, 35, 85), "K": (60, 12, 38, 90),
        "temperature": (27.0, 2.8, 20, 34), "humidity": (68, 7.0, 52, 82),
        "ph": (6.5, 0.45, 5.6, 7.6), "rainfall": (820, 140, 550, 1100),
    },
    "tomato": {
        "N": (135, 22, 85, 185), "P": (72, 14, 45, 110), "K": (80, 15, 50, 115),
        "temperature": (24.0, 2.8, 18, 31), "humidity": (67, 7.5, 50, 83),
        "ph": (6.4, 0.40, 5.6, 7.4), "rainfall": (650, 120, 420, 920),
    },
    "wheat": {
        "N": (118, 18, 75, 160), "P": (55, 10, 35, 80), "K": (38, 8, 20, 60),
        "temperature": (17.5, 3.0, 10, 25), "humidity": (55, 8.5, 35, 74),
        "ph": (6.8, 0.48, 5.8, 8.0), "rainfall": (520, 110, 320, 820),
    },
    "soybean": {
        "N": (32, 9, 15, 55), "P": (56, 10, 35, 80), "K": (42, 9, 22, 65),
        "temperature": (26.0, 2.6, 20, 33), "humidity": (72, 7.0, 55, 86),
        "ph": (6.5, 0.45, 5.6, 7.6), "rainfall": (840, 145, 550, 1150),
    },
    "sugarcane": {
        "N": (185, 28, 125, 260), "P": (80, 15, 50, 115), "K": (105, 18, 65, 150),
        "temperature": (29.0, 3.2, 21, 37), "humidity": (76, 6.5, 62, 90),
        "ph": (6.7, 0.50, 5.6, 7.9), "rainfall": (1480, 260, 1000, 2100),
    },
}

CROP_DEFAULT_SEASON = {
    "rice": ["Kharif", "Rabi"],
    "maize": ["Kharif", "Rabi"],
    "cotton": ["Kharif"],
    "groundnut": ["Kharif", "Rabi"],
    "chickpea": ["Rabi"],
    "chilli": ["Kharif", "Rabi"],
    "tomato": ["Kharif", "Rabi", "Summer"],
    "wheat": ["Rabi"],
    "soybean": ["Kharif"],
    "sugarcane": ["Annual", "Kharif"],
}


def generate_synthetic_crop_dataset(
    samples_per_crop: int = 220,
    seed: int = 42,
    out_path: Path | None = None,
) -> Path:
    """Generate a synthetic agronomic demonstration CSV clearly marked as synthetic."""
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    target = out_path or (DATASETS_DIR / "crop_recommendation_demo.csv")
    rng = np.random.default_rng(seed)

    rows: List[Dict[str, object]] = []
    for crop_key, dists in CROP_DEMO_PROFILES.items():
        seasons = CROP_DEFAULT_SEASON[crop_key]
        for _ in range(samples_per_crop):
            row: Dict[str, object] = {}
            for feat, (mu, sigma, lo, hi) in dists.items():
                val = float(np.clip(rng.normal(mu, sigma), lo, hi))
                row[feat] = round(val, 2)
            row["season"] = str(rng.choice(seasons))
            row["label"] = crop_key
            row["is_synthetic_demo"] = 1
            rows.append(row)

    df = pd.DataFrame(rows).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    df.to_csv(target, index=False)
    return target


def generate_synthetic_disease_risk_dataset(
    n_samples: int = 2400,
    seed: int = 101,
    out_path: Path | None = None,
) -> Path:
    """Generate a synthetic weather-disease-risk demonstration dataset."""
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    target = out_path or (DATASETS_DIR / "disease_risk_demo.csv")
    rng = np.random.default_rng(seed)

    crops = list(CROP_DEMO_PROFILES.keys())
    stages = ["Seedling", "Vegetative", "Flowering", "Grain/Pod Filling", "Maturity"]
    rows: List[Dict[str, object]] = []

    for _ in range(n_samples):
        crop = str(rng.choice(crops))
        stage = str(rng.choice(stages))
        temp = float(np.clip(rng.normal(26.5, 5.0), 12.0, 40.0))
        rh = float(np.clip(rng.normal(72.0, 14.0), 30.0, 99.0))
        rain = float(np.clip(rng.exponential(18.0), 0.0, 120.0))
        prev_occ = int(rng.random() < 0.28)

        # Mechanistic weather risk index + realistic variance
        risk_score = 0.0
        if rh >= 82:
            risk_score += 2.2
        elif rh >= 70:
            risk_score += 1.0

        if 18 <= temp <= 30:
            risk_score += 1.0
        elif temp > 34:
            risk_score -= 0.4

        if rain >= 25:
            risk_score += 1.8
        elif rain >= 8:
            risk_score += 0.9

        if prev_occ == 1:
            risk_score += 1.6

        if stage in ("Vegetative", "Flowering"):
            risk_score += 0.7

        if crop in ("tomato", "rice", "chilli", "groundnut"):
            risk_score += 0.4

        risk_score += float(rng.normal(0.0, 0.35))

        if risk_score >= 4.0:
            risk_level = "High"
        elif risk_score >= 2.2:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        rows.append({
            "crop_key": crop,
            "temperature": round(temp, 2),
            "humidity": round(rh, 2),
            "rainfall": round(rain, 2),
            "growth_stage": stage,
            "previous_occurrence": prev_occ,
            "risk_level": risk_level,
            "is_synthetic_demo": 1,
        })

    df = pd.DataFrame(rows)
    df.to_csv(target, index=False)
    return target


def write_dataset_manifest() -> Path:
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    models_dir = BASE_DIR / "models"
    real_crop = DATASETS_DIR / "crop_recommendation_real.csv"
    plant_village = DATASETS_DIR / "PlantVillage"
    cnn_model = models_dir / "plant_disease_mobilenetv2.keras"
    cnn_metrics_path = models_dir / "cnn_disease_metrics.json"
    cnn_metrics = json.loads(cnn_metrics_path.read_text(encoding="utf-8")) if cnn_metrics_path.exists() else None
    manifest = {
        "status": "MODELS_TRAINED_REQUIRES_FIELD_VALIDATION" if cnn_model.exists() and real_crop.exists() else (
            "REAL_CROP_DATASET_DOWNLOADED" if real_crop.exists() else "SYNTHETIC_DEMONSTRATION_DATA"
        ),
        "warning": (
            "AgriPilot ML models and software rules are decision-support/screening aids, NOT official lab or field prescriptions. "
            "disease_risk_demo.csv is synthetic demonstration data; crop_recommendation_real.csv is a Kaggle educational benchmark "
            "(not farm-level regional validation); PlantVillage is a controlled-background image benchmark (not field validation)."
        ),
        "trained_models": {
            "crop_recommender": {
                "path": "models/crop_rf_model.joblib",
                "metrics_path": "models/crop_model_metrics.json",
                "dataset": "crop_recommendation_real.csv" if real_crop.exists() else "crop_recommendation_demo.csv",
                "is_regional_validated": False,
            },
            "disease_risk": {
                "path": "models/disease_risk_model.joblib",
                "metrics_path": "models/disease_risk_metrics.json",
                "dataset": "disease_risk_demo.csv",
                "is_synthetic_demo": True,
                "replace_command": "python -m ml.disease_risk_model --dataset path/to/observed_disease_risk.csv",
                "required_columns": ["temperature", "humidity", "rainfall", "previous_occurrence", "crop_key", "growth_stage", "risk_level"],
            },
            "plant_disease_cnn": {
                "trained": cnn_model.exists(),
                "path": "models/plant_disease_mobilenetv2.keras",
                "labels_path": "models/plant_disease_labels.json",
                "metrics_path": "models/cnn_disease_metrics.json",
                "confusion_matrix_path": "models/cnn_confusion_matrix.png",
                "num_classes": cnn_metrics["num_classes"] if cnn_metrics else None,
                "test_accuracy": cnn_metrics["test_accuracy"] if cnn_metrics else None,
                "test_top3_accuracy": cnn_metrics.get("test_top3_accuracy") if cnn_metrics else None,
                "test_f1_macro": cnn_metrics["test_f1_macro"] if cnn_metrics else None,
                "max_per_class": cnn_metrics.get("max_per_class") if cnn_metrics else None,
                "is_field_validated": False,
            },
        },
        "apis": {
            "open_meteo": {
                "status": "integrated",
                "key_required": False,
                "purpose": "Geocoding, current weather and forecasts",
                "url": "https://open-meteo.com/",
                "license": "CC BY 4.0 attribution required; free endpoint is for non-commercial use under provider terms",
            },
            "nasa_power": {
                "status": "integrated",
                "key_required": False,
                "purpose": "Daily gridded historical agriculture-weather observations",
                "url": "https://power.larc.nasa.gov/docs/services/api/",
            },
            "soilgrids": {
                "status": "integrated",
                "key_required": False,
                "purpose": "Mapped topsoil property reference estimates; not laboratory results",
                "url": "https://rest.isric.org/soilgrids/v2.0/docs",
                "license": "Check ISRIC data policy and attribution for reuse",
            },
            "ollama": {
                "status": "integrated",
                "key_required": False,
                "purpose": "Local model inference through Ollama's localhost API",
                "url": "https://ollama.com/",
            },
            "hosted_llm": {
                "status": "optional",
                "key_required": True,
                "purpose": "Optional hosted assistant provider; user supplies provider credentials",
            },
        },
        "real_datasets_instructions": {
            "crop_recommendation": {
                "name": "Crop Recommendation Dataset (Kaggle / Atharva Ingle)",
                "url": "https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset",
                "target_file": "data/datasets/crop_recommendation_real.csv",
                "required_columns": ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"],
                "license": "Apache-2.0 per Kaggle dataset page; preserve attribution and verify current source terms",
                "download_command": "python data/download_datasets.py crop",
                "downloaded": real_crop.exists(),
                "retrain_command": "python ml/train_crop_model.py --dataset data/datasets/crop_recommendation_real.csv",
            },
            "plant_disease_images": {
                "name": "PlantVillage Leaf Disease Dataset",
                "url": "https://huggingface.co/datasets/mohanty/PlantVillage",
                "target_directory": "data/datasets/PlantVillage/",
                "image_class_directory": "data/datasets/PlantVillage/raw/color/",
                "license": "CC BY-SA 3.0 per Hugging Face dataset metadata; preserve attribution and share-alike terms",
                "download_command": "python data/download_datasets.py plantvillage",
                "archive_size_bytes": 2184723441,
                "downloaded": (plant_village / ".download_complete").is_file(),
                "image_count": 54305 if (plant_village / ".download_complete").is_file() else None,
                "class_count": 38 if (plant_village / ".download_complete").is_file() else None,
                "retrain_command": "python ml/train_disease_model.py --data-dir data/datasets/PlantVillage",
            },
        },
    }
    manifest_path = DATASETS_DIR / "dataset_info.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


if __name__ == "__main__":
    p1 = generate_synthetic_crop_dataset()
    p2 = generate_synthetic_disease_risk_dataset()
    pm = write_dataset_manifest()
    print(f"Generated synthetic demo crop dataset: {p1}")
    print(f"Generated synthetic demo disease risk dataset: {p2}")
    print(f"Wrote dataset manifest: {pm}")
