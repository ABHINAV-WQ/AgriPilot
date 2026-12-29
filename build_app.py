"""Cross-platform PyInstaller build helper.

Bundles runtime assets, reference JSON/CSV demo datasets, trained models, SQL
schema, and all 23 translation files while deliberately excluding the local
SQLite database, the Kaggle crop benchmark CSV, and the 2.18 GB raw
PlantVillage training archive from the distributable package.
"""

from __future__ import annotations

import platform
import plistlib
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple


ROOT = Path(__file__).resolve().parent


def bundled_resources(root: Path = ROOT) -> List[Tuple[Path, str]]:
    """Return (source_path, destination_dir) pairs to include in PyInstaller builds."""
    candidates: List[Tuple[Path, str]] = [
        (root / "assets", "assets"),
        (root / "data" / "crop_profiles", "data/crop_profiles"),
        (root / "data" / "disease_knowledge", "data/disease_knowledge"),
        (root / "data" / "fertilizer_reference", "data/fertilizer_reference"),
        (root / "data" / "validation_templates", "data/validation_templates"),
        (root / "data" / "datasets" / "dataset_info.json", "data/datasets"),
        (root / "data" / "datasets" / "crop_recommendation_demo.csv", "data/datasets"),
        (root / "data" / "datasets" / "disease_risk_demo.csv", "data/datasets"),
        (root / "database" / "schema.sql", "database"),
        (root / "models", "models"),
        (root / "translations", "translations"),
    ]
    return [(src, dst) for src, dst in candidates if src.exists()]


def main() -> int:
    separator = ";" if platform.system() == "Windows" else ":"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "AgriPilot",
        "--hidden-import",
        "sklearn.utils._cython_blas",
        "--hidden-import",
        "sklearn.neighbors._typedefs",
        "--hidden-import",
        "sklearn.neighbors._quad_tree",
        "--hidden-import",
        "sklearn.tree._utils",
        "--hidden-import",
        "services.connectivity",
        "--hidden-import",
        "services.soil_ocr",
        "--hidden-import",
        "services.app_paths",
    ]
    for src, dst in bundled_resources(ROOT):
        rel = src.relative_to(ROOT)
        command.extend(["--add-data", f"{rel}{separator}{dst}"])
    command.append("main.py")
    result = subprocess.call(command, cwd=ROOT)
    if result != 0:
        return result
    if platform.system() == "Darwin":
        info_plist = ROOT / "dist" / "AgriPilot.app" / "Contents" / "Info.plist"
        if info_plist.is_file():
            with info_plist.open("rb") as source:
                metadata = plistlib.load(source)
            metadata["NSLocationUsageDescription"] = (
                "AgriPilot uses your approximate location only when you request a weather lookup."
            )
            with info_plist.open("wb") as target:
                plistlib.dump(metadata, target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
