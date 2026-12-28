"""TensorFlow / Keras MobileNetV2 Training Pipeline for Plant Disease Detection.

Accepts a PlantVillage-style directory structure, including nested Kaggle /
Hugging Face layouts:
    data/datasets/PlantVillage/raw/color/
        Tomato___Early_blight/
        Tomato___Late_blight/
        Tomato___healthy/
        ...

Fast CPU-friendly transfer learning (default):
    Extracts frozen MobileNetV2 bottleneck features once per image, trains a
    regularized classification head for multiple epochs with class weights and
    early stopping, then reassembles and self-verifies the full end-to-end
    Keras model (raw [0..255] image -> preprocess_input -> MobileNetV2 -> head).

Run:
    python ml/train_disease_model.py --data-dir data/datasets/PlantVillage --img-size 128 --max-per-class 300 --epochs 25
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
DEFAULT_CNN_PATH = MODELS_DIR / "plant_disease_mobilenetv2.keras"
DEFAULT_LABELS_PATH = MODELS_DIR / "plant_disease_labels.json"
DEFAULT_METRICS_PATH = MODELS_DIR / "cnn_disease_metrics.json"
DEFAULT_CM_PATH = MODELS_DIR / "cnn_confusion_matrix.png"


def _resolve_class_directory(dataset_root: Path) -> Path:
    """Find a nested directory whose immediate child folders contain images."""
    image_suffixes = {".jpg", ".jpeg", ".png", ".bmp"}
    candidates = [dataset_root] + [path for path in dataset_root.rglob("*") if path.is_dir()]
    for candidate in candidates:
        children = [path for path in candidate.iterdir() if path.is_dir()]
        image_classes = [
            child for child in children
            if any(file.suffix.lower() in image_suffixes for file in child.iterdir() if file.is_file())
        ]
        if len(image_classes) >= 2:
            return candidate
    raise ValueError(
        f"No image class-folder layout was found under {dataset_root}. "
        "Expected class subfolders containing image files."
    )


def _save_confusion_matrix(
    true_labels: np.ndarray,
    predicted_labels: np.ndarray,
    class_names: List[str],
    test_acc: float,
    out_path: Path,
) -> None:
    cm = confusion_matrix(true_labels, predicted_labels, labels=list(range(len(class_names))))
    # Normalize per true class for readability across 38 classes
    row_sums = cm.sum(axis=1, keepdims=True)
    cm_norm = np.divide(cm.astype(np.float32), np.maximum(row_sums, 1))
    short_names = [
        name.replace("___", ": ").replace("_", " ").replace("(including sour)", "")[:26]
        for name in class_names
    ]
    fig_size = max(8.0, min(14.0, len(class_names) * 0.34))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.88), dpi=130)
    im = ax.imshow(cm_norm, interpolation="nearest", cmap="YlGn", vmin=0.0, vmax=1.0)
    ax.figure.colorbar(im, ax=ax, fraction=0.035, pad=0.02, label="Row-Normalized Recall")
    ticks = np.arange(len(class_names))
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels(short_names, rotation=90, fontsize=6.5)
    ax.set_yticklabels(short_names, fontsize=6.5)
    ax.set_xlabel("Predicted Class", fontsize=10)
    ax.set_ylabel("True Class", fontsize=10)
    ax.set_title(
        f"MobileNetV2 PlantVillage Confusion Matrix (Test Acc: {test_acc * 100:.2f}%, {len(class_names)} Classes)\n"
        "[Controlled Benchmark — Not Field Validation]",
        fontsize=11,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _top_k_accuracy(true_labels: np.ndarray, probs: np.ndarray, k: int = 3) -> float:
    k_eff = min(k, probs.shape[1])
    top_k = np.argsort(probs, axis=1)[:, -k_eff:]
    hits = np.any(top_k == true_labels[:, None], axis=1)
    return float(np.mean(hits))


def train_cnn_disease_model(
    data_dir: Path | str,
    epochs: int = 25,
    batch_size: int = 32,
    img_size: int = 128,
    threads: int = 8,
    max_per_class: int = 0,
    seed: int = 42,
    mode: str = "fast-transfer",
) -> Dict[str, Any]:
    """Train MobileNetV2 transfer-learning classifier on PlantVillage folders."""
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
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
            "Download PlantVillage and extract class folders there."
        )
    dataset_root = _resolve_class_directory(dataset_root)

    if epochs < 1 or batch_size < 1 or img_size < 96 or threads < 1:
        raise ValueError("epochs, batch size, threads must be positive and image size must be at least 96.")
    if mode not in ("fast-transfer", "end-to-end"):
        raise ValueError("mode must be 'fast-transfer' or 'end-to-end'.")

    tf.random.set_seed(seed)
    np.random.seed(seed)
    try:
        tf.config.threading.set_intra_op_parallelism_threads(threads)
        tf.config.threading.set_inter_op_parallelism_threads(max(1, threads // 2))
    except RuntimeError:
        # Threading cannot be changed after TF runtime initializes in the same process
        pass

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    class_dirs = sorted(path for path in dataset_root.iterdir() if path.is_dir())
    class_names = [path.name for path in class_dirs]
    train_paths, train_labels = [], []
    val_paths, val_labels = [], []
    test_paths, test_labels = [], []
    total_available_images = 0
    image_suffixes = {".jpg", ".jpeg", ".png", ".bmp"}

    for label, class_dir in enumerate(class_dirs):
        image_paths = sorted(
            str(path) for path in class_dir.iterdir()
            if path.is_file() and path.suffix.lower() in image_suffixes
        )
        total_available_images += len(image_paths)
        if len(image_paths) < 3:
            raise ValueError(f"Class '{class_dir.name}' needs at least 3 images for train/validation/test splits.")
        if max_per_class and len(image_paths) > max_per_class:
            chosen_idx = np.sort(rng.choice(len(image_paths), size=max_per_class, replace=False))
            image_paths = [image_paths[i] for i in chosen_idx]
        train_val, class_test = train_test_split(image_paths, test_size=0.1, random_state=seed)
        class_train, class_val = train_test_split(train_val, test_size=1 / 9, random_state=seed)
        train_paths.extend(class_train)
        train_labels.extend([label] * len(class_train))
        val_paths.extend(class_val)
        val_labels.extend([label] * len(class_val))
        test_paths.extend(class_test)
        test_labels.extend([label] * len(class_test))

    print(
        f"Dataset: {dataset_root} | Classes: {len(class_names)} | "
        f"Available: {total_available_images} | Using: {len(train_paths) + len(val_paths) + len(test_paths)} "
        f"(train={len(train_paths)}, val={len(val_paths)}, test={len(test_paths)}) | "
        f"max_per_class={max_per_class or 'all'} | img_size={img_size} | mode={mode}",
        flush=True,
    )

    def make_dataset(paths, labels, shuffle):
        dataset = tf.data.Dataset.from_tensor_slices((paths, labels))
        if shuffle:
            dataset = dataset.shuffle(len(paths), seed=seed, reshuffle_each_iteration=True)

        def load_image(path, label):
            image = tf.io.decode_image(
                tf.io.read_file(path), channels=3, expand_animations=False
            )
            image.set_shape((None, None, 3))
            image = tf.image.resize(image, (img_size, img_size))
            return image, label

        dataset = dataset.map(load_image, num_parallel_calls=tf.data.AUTOTUNE)
        return dataset.batch(batch_size).prefetch(1)

    t0 = time.time()
    base_model = keras.applications.MobileNetV2(
        input_shape=(img_size, img_size, 3),
        include_top=False,
        weights="imagenet",
    )
    base_model.trainable = False

    # Compute balanced class weights to handle severe PlantVillage class imbalance
    y_train_arr = np.asarray(train_labels, dtype=np.int32)
    y_val_arr = np.asarray(val_labels, dtype=np.int32)
    y_test_arr = np.asarray(test_labels, dtype=np.int32)
    cw_vals = compute_class_weight(
        class_weight="balanced",
        classes=np.arange(len(class_names)),
        y=y_train_arr,
    )
    class_weights = {int(i): float(w) for i, w in enumerate(cw_vals)}

    if mode == "fast-transfer":
        # Extract frozen MobileNetV2 bottleneck features once (huge speedup on CPU)
        feat_inputs = keras.Input(shape=(img_size, img_size, 3))
        feat_x = keras.applications.mobilenet_v2.preprocess_input(feat_inputs)
        feat_x = base_model(feat_x, training=False)
        feat_out = keras.layers.GlobalAveragePooling2D()(feat_x)
        extractor = keras.Model(feat_inputs, feat_out, name="mobilenetv2_feature_extractor")

        def extract_split(paths: List[str], split_name: str) -> np.ndarray:
            ds = tf.data.Dataset.from_tensor_slices(paths)

            def _load(p):
                img = tf.io.decode_image(tf.io.read_file(p), channels=3, expand_animations=False)
                img.set_shape((None, None, 3))
                return tf.image.resize(img, (img_size, img_size))

            ds = ds.map(_load, num_parallel_calls=4).batch(batch_size).prefetch(1)
            chunks: List[np.ndarray] = []
            seen = 0
            ts = time.time()
            total = len(paths)
            for batch_imgs in ds:
                feats = extractor(batch_imgs, training=False).numpy().astype(np.float32)
                chunks.append(feats)
                seen += len(feats)
                if seen % (batch_size * 25) == 0 or seen == total:
                    elapsed = max(0.1, time.time() - ts)
                    print(
                        f"  [{split_name}] {seen}/{total} ({seen/elapsed:.1f} imgs/s)",
                        flush=True,
                    )
            return np.concatenate(chunks, axis=0)

        print("Extracting MobileNetV2 bottleneck features...", flush=True)
        X_train = extract_split(train_paths, "train")
        X_val = extract_split(val_paths, "val")
        X_test = extract_split(test_paths, "test")
        feat_dim = X_train.shape[1]

        head_inputs = keras.Input(shape=(feat_dim,), name="bottleneck_features")
        hx = keras.layers.Dropout(0.30)(head_inputs)
        hx = keras.layers.Dense(
            256,
            activation="relu",
            kernel_regularizer=keras.regularizers.l2(1e-4),
        )(hx)
        hx = keras.layers.BatchNormalization()(hx)
        hx = keras.layers.Dropout(0.25)(hx)
        head_outputs = keras.layers.Dense(len(class_names), activation="softmax", name="predictions")(hx)
        head = keras.Model(head_inputs, head_outputs, name="disease_classifier_head")
        head.compile(
            optimizer=keras.optimizers.Adam(learning_rate=1e-3),
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"],
        )

        callbacks = [
            keras.callbacks.EarlyStopping(
                monitor="val_loss", patience=5, restore_best_weights=True
            ),
            keras.callbacks.ReduceLROnPlateau(
                monitor="val_loss", factor=0.5, patience=2, min_lr=1e-5
            ),
        ]
        print("Training classification head on extracted features...", flush=True)
        history = head.fit(
            X_train,
            y_train_arr,
            validation_data=(X_val, y_val_arr),
            epochs=epochs,
            batch_size=64,
            class_weight=class_weights,
            callbacks=callbacks,
            verbose=2,
        )

        val_loss, val_acc = head.evaluate(X_val, y_val_arr, verbose=0)
        test_loss, _test_acc_k = head.evaluate(X_test, y_test_arr, verbose=0)
        probabilities = head.predict(X_test, batch_size=64, verbose=0)

        # Reassemble full end-to-end Keras model accepting raw [0..255] images
        full_inputs = keras.Input(shape=(img_size, img_size, 3), name="leaf_image_rgb")
        fx = keras.applications.mobilenet_v2.preprocess_input(full_inputs)
        fx = base_model(fx, training=False)
        fx = keras.layers.GlobalAveragePooling2D()(fx)
        full_outputs = head(fx)
        model = keras.Model(full_inputs, full_outputs, name="agripilot_mobilenetv2")
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=1e-3),
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"],
        )

        # Self-verify reassembled model matches head output on real test images
        verify_n = min(4, len(test_paths))
        verify_imgs = np.stack([
            tf.image.resize(
                tf.io.decode_image(tf.io.read_file(test_paths[i]), channels=3, expand_animations=False),
                (img_size, img_size),
            ).numpy()
            for i in range(verify_n)
        ], axis=0).astype(np.float32)
        full_probs = model.predict(verify_imgs, verbose=0)
        max_diff = float(np.max(np.abs(full_probs - probabilities[:verify_n])))
        if max_diff > 1e-4:
            raise RuntimeError(f"Reassembled model verification failed (max prob diff={max_diff:.6f}).")
        print(f"Reassembled end-to-end model verified (max diff={max_diff:.2e}).", flush=True)

        # Free feature matrices promptly on low-RAM machines
        del X_train, X_val, X_test
        gc.collect()
    else:
        train_ds = make_dataset(train_paths, train_labels, shuffle=True)
        val_ds = make_dataset(val_paths, val_labels, shuffle=False)
        test_ds = make_dataset(test_paths, test_labels, shuffle=False)

        data_aug = keras.Sequential([
            keras.layers.RandomFlip("horizontal_and_vertical"),
            keras.layers.RandomRotation(0.15),
            keras.layers.RandomZoom(0.1),
        ])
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
        history = model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=epochs,
            class_weight=class_weights,
            verbose=2,
        )
        val_loss, val_acc = model.evaluate(val_ds, verbose=0)
        test_loss, _test_acc_k = model.evaluate(test_ds, verbose=0)
        probabilities = model.predict(test_ds, verbose=0)

    train_seconds = round(time.time() - t0, 1)
    true_labels = y_test_arr.astype(int)
    predicted_labels = np.argmax(probabilities, axis=1)
    test_acc = float(accuracy_score(true_labels, predicted_labels))
    test_top3 = _top_k_accuracy(true_labels, probabilities, k=3)
    class_report = classification_report(
        true_labels,
        predicted_labels,
        labels=list(range(len(class_names))),
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    _save_confusion_matrix(true_labels, predicted_labels, class_names, test_acc, DEFAULT_CM_PATH)

    model_tmp = DEFAULT_CNN_PATH.with_name("plant_disease_mobilenetv2.tmp.keras")
    labels_tmp = DEFAULT_LABELS_PATH.with_suffix(".json.tmp")
    model.save(model_tmp)
    labels_tmp.write_text(json.dumps(class_names, indent=2), encoding="utf-8")
    model_tmp.replace(DEFAULT_CNN_PATH)
    labels_tmp.replace(DEFAULT_LABELS_PATH)

    metrics = {
        "architecture": "MobileNetV2 (ImageNet Transfer Learning)",
        "training_mode": mode,
        "dataset": "PlantVillage",
        "dataset_license": "CC BY-SA 3.0",
        "dataset_note": "Public mirror; PlantVillage is a controlled-image benchmark, not field validation.",
        "num_classes": len(class_names),
        "classes": class_names,
        "epochs_requested": epochs,
        "epochs_run": len(history.history.get("loss", [])),
        "batch_size": batch_size,
        "image_size": img_size,
        "max_per_class": max_per_class if max_per_class else None,
        "total_available_images": total_available_images,
        "training_samples": len(train_paths),
        "validation_samples": len(val_paths),
        "test_samples": int(len(true_labels)),
        "training_seconds": train_seconds,
        "val_accuracy": round(float(val_acc), 4),
        "val_loss": round(float(val_loss), 4),
        "test_accuracy": round(test_acc, 4),
        "test_top3_accuracy": round(test_top3, 4),
        "test_precision_macro": round(float(precision_score(true_labels, predicted_labels, average="macro", zero_division=0)), 4),
        "test_recall_macro": round(float(recall_score(true_labels, predicted_labels, average="macro", zero_division=0)), 4),
        "test_f1_macro": round(float(f1_score(true_labels, predicted_labels, average="macro", zero_division=0)), 4),
        "test_f1_weighted": round(float(f1_score(true_labels, predicted_labels, average="weighted", zero_division=0)), 4),
        "test_loss": round(float(test_loss), 4),
        "classification_report": class_report,
        "split_note": (
            "Stratified random image-level 80/10/10 split "
            + (f"(capped at {max_per_class} images/class for CPU training); " if max_per_class else "(full dataset); ")
            + "not location-, plant-, or near-duplicate-group-aware."
        ),
        "history": {k: [float(v) for v in vals] for k, vals in history.history.items()},
        "model_path": f"models/{DEFAULT_CNN_PATH.name}",
        "labels_path": f"models/{DEFAULT_LABELS_PATH.name}",
        "confusion_matrix_path": f"models/{DEFAULT_CM_PATH.name}",
    }
    DEFAULT_METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train AgriPilot MobileNetV2 Plant Disease CNN")
    parser.add_argument("--data-dir", type=str, required=True, help="Path to PlantVillage class-folder dataset")
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--img-size", type=int, default=128)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument(
        "--max-per-class",
        type=int,
        default=0,
        help="Optional cap on images per class (0 uses all images; e.g. 300 for fast CPU training)",
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=("fast-transfer", "end-to-end"),
        default="fast-transfer",
        help="fast-transfer extracts frozen MobileNetV2 features once; end-to-end runs full graph every epoch",
    )
    args = parser.parse_args()
    res = train_cnn_disease_model(
        args.data_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        img_size=args.img_size,
        threads=args.threads,
        max_per_class=args.max_per_class,
        mode=args.mode,
    )
    print(
        f"Saved CNN model to {res['model_path']} | "
        f"Test Acc={res['test_accuracy']*100:.2f}% | "
        f"Top-3={res['test_top3_accuracy']*100:.2f}% | "
        f"Macro F1={res['test_f1_macro']*100:.2f}% | "
        f"Time={res['training_seconds']}s"
    )
