"""Feature validation, missing-value handling, and OpenCV image preprocessing."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

from PIL import Image


CROP_FEATURE_BOUNDS = {
    "N": (0.0, 400.0, 90.0),
    "P": (0.0, 200.0, 40.0),
    "K": (0.0, 400.0, 45.0),
    "temperature": (-5.0, 55.0, 26.0),
    "humidity": (5.0, 100.0, 72.0),
    "ph": (3.0, 10.5, 6.5),
    "rainfall": (0.0, 4500.0, 850.0),
}


def validate_and_impute_crop_inputs(raw: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Validate numeric crop recommendation inputs and impute missing values cleanly."""
    cleaned: Dict[str, Any] = {}
    imputed_fields: List[str] = []

    for key, (low, high, default_val) in CROP_FEATURE_BOUNDS.items():
        val = raw.get(key)
        if val is None or str(val).strip() == "":
            cleaned[key] = default_val
            imputed_fields.append(f"{key} (imputed={default_val})")
            continue
        try:
            fval = float(val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid numeric value for '{key}': {val}") from exc
        if fval < low or fval > high:
            raise ValueError(f"'{key}' value {fval} is outside realistic range [{low}, {high}].")
        cleaned[key] = fval

    season = str(raw.get("season") or "Kharif").strip()
    if season not in ("Kharif", "Rabi", "Summer", "Annual"):
        season = "Kharif"
    cleaned["season"] = season
    return cleaned, imputed_fields


def preprocess_leaf_image(image_path: str, target_size: Tuple[int, int] = (224, 224)) -> Tuple[np.ndarray, Dict[str, float]]:
    """Preprocess leaf image using OpenCV (or PIL fallback) and extract visual lesion metrics."""
    if cv2 is not None:
        bgr = cv2.imread(image_path)
        if bgr is None:
            raise ValueError(f"Unable to read image file: {image_path}")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, target_size, interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(resized, cv2.COLOR_RGB2HSV)
    else:
        img = Image.open(image_path).convert("RGB").resize(target_size)
        resized = np.array(img)
        hsv = None

    # Normalized float32 tensor in [-1, 1] suitable for MobileNetV2
    arr = resized.astype(np.float32)
    mobilenet_batch = np.expand_dims((arr / 127.5) - 1.0, axis=0)

    # Visual diagnostic statistics for transparency & fallback screening
    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]
    total_px = float(arr.shape[0] * arr.shape[1])

    healthy_green_mask = (g > r * 1.05) & (g > b * 1.05) & (g > 45)
    yellow_chlorosis_mask = (r > 120) & (g > 110) & (b < 95) & (np.abs(r - g) < 55)
    brown_necrosis_mask = (r > g) & (g >= b * 0.8) & (r < 185) & (r > 55) & (~healthy_green_mask)
    dark_blight_mask = (r < 75) & (g < 75) & (b < 75)

    stats = {
        "green_ratio": round(float(np.sum(healthy_green_mask) / total_px), 4),
        "yellow_ratio": round(float(np.sum(yellow_chlorosis_mask) / total_px), 4),
        "brown_ratio": round(float(np.sum(brown_necrosis_mask) / total_px), 4),
        "dark_ratio": round(float(np.sum(dark_blight_mask) / total_px), 4),
        "mean_r": round(float(np.mean(r)), 2),
        "mean_g": round(float(np.mean(g)), 2),
        "mean_b": round(float(np.mean(b)), 2),
        "mean_saturation": round(float(np.mean(hsv[:, :, 1])) if hsv is not None else 0.0, 2),
    }
    return mobilenet_batch, stats
