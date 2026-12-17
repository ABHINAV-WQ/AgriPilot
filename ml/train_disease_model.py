"""TensorFlow / Keras MobileNetV2 Training Pipeline for Plant Disease Detection.

Expects a PlantVillage-style directory structure:
    data/datasets/PlantVillage/
        Tomato___Early_Blight/
        Tomato___Late_Blight/
        Tomato___Healthy/
        ...

Run:
    python ml/train_disease_model.py --data-dir data/datasets/PlantVillage --epochs 10
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
DEFAULT_CNN_PATH = MODELS_DIR / "plant_disease_mobilenetv2.keras"
DEFAULT_LABELS_PATH = MODELS_DIR / "plant_disease_labels.json"
DEFAULT_METRICS_PATH = MODELS_DIR / "cnn_disease_metrics.json"


def train_cnn_disease_model(
    data_dir: Path | str,
    epochs: int = 10,
    batch_size: int = 32,
    img_size: int = 224,
) -> Dict[str, Any]:
    """Train MobileNetV2 transfer-learning classifier on PlantVillage folders."""
    try:
        import tensorflow as tf
        from tensorflow import keras
    except ImportError as exc:
        raise RuntimeError(
            "TensorFlow is required to train the MobileNetV2 CNN model. "
            "Install it with: pip install tensorflow"
        ) from exc

    dataset_root = Path(data_dir)
    if not dataset_root.exists():
        raise FileNotFoundError(
            f"Dataset directory not found: {dataset_root}. "
            "Download PlantVillage from Kaggle and extract class folders there."
        )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    train_ds = keras.utils.image_dataset_from_directory(
        dataset_root,
        validation_split=0.2,
        subset="training",
        seed=42,
        image_size=(img_size, img_size),
        batch_size=batch_size,
    )
    val_ds = keras.utils.image_dataset_from_directory(
        dataset_root,
        validation_split=0.2,
        subset="validation",
        seed=42,
        image_size=(img_size, img_size),
        batch_size=batch_size,
    )

    class_names = list(train_ds.class_names)
    autotune = tf.data.AUTOTUNE
    train_ds = train_ds.prefetch(buffer_size=autotune)
    val_ds = val_ds.prefetch(buffer_size=autotune)

    data_aug = keras.Sequential([
        keras.layers.RandomFlip("horizontal_and_vertical"),
        keras.layers.RandomRotation(0.15),
        keras.layers.RandomZoom(0.1),
    ])

    base_model = keras.applications.MobileNetV2(
        input_shape=(img_size, img_size, 3),
        include_top=False,
        weights="imagenet",
    )
    base_model.trainable = False

    inputs = keras.Input(shape=(img_size, img_size, 3))
    x = data_aug(inputs)
    x = keras.applications.mobilenet_v2.preprocess_input(x)
    x = base_model(x, training=False)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dropout(0.25)(x)
    outputs = keras.layers.Dense(len(class_names), activation="softmax")(x)
    model = keras.Model(inputs, outputs)

    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )

    history = model.fit(train_ds, validation_data=val_ds, epochs=epochs)
    val_loss, val_acc = model.evaluate(val_ds)

    model.save(DEFAULT_CNN_PATH)
    DEFAULT_LABELS_PATH.write_text(json.dumps(class_names, indent=2), encoding="utf-8")

    metrics = {
        "architecture": "MobileNetV2 (ImageNet Transfer Learning)",
        "num_classes": len(class_names),
        "classes": class_names,
        "epochs": epochs,
        "val_accuracy": round(float(val_acc), 4),
        "val_loss": round(float(val_loss), 4),
        "history": {k: [float(v) for v in vals] for k, vals in history.history.items()},
        "model_path": str(DEFAULT_CNN_PATH),
    }
    DEFAULT_METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train AgriPilot MobileNetV2 Plant Disease CNN")
    parser.add_argument("--data-dir", type=str, required=True, help="Path to PlantVillage class-folder dataset")
    parser.add_argument("--epochs", type=int, default=10)
    args = parser.parse_args()
    res = train_cnn_disease_model(args.data_dir, epochs=args.epochs)
    print(f"Saved CNN model to {res['model_path']} | Val Accuracy={res['val_accuracy']*100:.2f}%")
