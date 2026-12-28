"""Cross-platform PyInstaller build helper."""

from __future__ import annotations

import platform
import plistlib
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def bundled_resources() -> list[tuple[Path, str]]:
    """Return runtime resources without bundling private databases or raw datasets."""
    return [
        (ROOT / "assets", "assets"),
        (ROOT / "data" / "crop_profiles", "data/crop_profiles"),
        (ROOT / "data" / "disease_knowledge", "data/disease_knowledge"),
        (ROOT / "data" / "fertilizer_reference", "data/fertilizer_reference"),
        (ROOT / "data" / "datasets" / "crop_recommendation_demo.csv", "data/datasets"),
        (ROOT / "data" / "datasets" / "disease_risk_demo.csv", "data/datasets"),
        (ROOT / "data" / "datasets" / "dataset_info.json", "data/datasets"),
        (ROOT / "database" / "schema.sql", "database"),
        (ROOT / "models", "models"),
        (ROOT / "translations", "translations"),
    ]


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
    ]
    for source, destination in bundled_resources():
        if not source.exists():
            raise FileNotFoundError(f"Required packaged resource is missing: {source}")
        command.extend(["--add-data", f"{source}{separator}{destination}"])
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
