"""Download public AgriPilot datasets from their listed Kaggle sources."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys
import subprocess
import zipfile
from pathlib import Path, PurePosixPath
from typing import Optional, Tuple

import requests


ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "datasets"
KAGGLE_API = "https://www.kaggle.com/api/v1/datasets/download"
CROP_SLUG = "atharvaingle/crop-recommendation-dataset"
PLANTVILLAGE_URL = "https://huggingface.co/datasets/mohanty/PlantVillage/resolve/main/data.zip?download=true"
REQUIRED_CROP_COLUMNS = {"N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"}


def _auth() -> Optional[Tuple[str, str]]:
    username = os.getenv("KAGGLE_USERNAME")
    key = os.getenv("KAGGLE_KEY")
    if username and key:
        return username, key
    return None


def _download(slug: str, archive: Path) -> None:
    response = requests.get(
        f"{KAGGLE_API}/{slug}",
        auth=_auth(),
        stream=True,
        timeout=(20, 120),
    )
    if response.status_code in (401, 403):
        raise RuntimeError(
            "Kaggle requires authentication for this dataset. Set KAGGLE_USERNAME and "
            "KAGGLE_KEY from your Kaggle account, then retry."
        )
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "").lower()
    if "json" in content_type or "text/html" in content_type:
        message = response.text[:300]
        raise RuntimeError(f"Kaggle returned a non-archive response: {message}")

    _write_response(response, archive, validate_zip=True)


def _download_url(url: str, archive: Path) -> None:
    if archive.is_file() and zipfile.is_zipfile(archive):
        return
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise RuntimeError("The curl command is required to download the large PlantVillage archive.")
    archive.parent.mkdir(parents=True, exist_ok=True)
    command = [
        curl,
        "--fail",
        "--location",
        "--retry", "5",
        "--retry-all-errors",
        "--retry-delay", "5",
        "--continue-at", "-",
        "--output", str(archive),
    ]
    if platform.system() == "Windows":
        command.insert(1, "--ssl-no-revoke")
    command.append(url)
    subprocess.run(command, check=True)
    if not zipfile.is_zipfile(archive):
        raise RuntimeError(
            "PlantVillage archive download is incomplete. Re-run this command to resume it."
        )


def _write_response(
    response: requests.Response,
    archive: Path,
    append: bool = False,
    validate_zip: bool = True,
) -> None:
    content_type = response.headers.get("Content-Type", "").lower()
    if "json" in content_type or "text/html" in content_type:
        message = response.text[:300]
        raise RuntimeError(f"Dataset host returned a non-archive response: {message}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    mode = "ab" if append else "wb"
    written = 0
    with archive.open(mode) as target:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                target.write(chunk)
                written += len(chunk)
                if written and written % (100 * 1024 * 1024) < 1024 * 1024:
                    print(f"Downloaded {archive.name}: {(archive.stat().st_size / 1024**3):.2f} GiB", flush=True)
    if validate_zip and not zipfile.is_zipfile(archive):
        raise RuntimeError(f"Downloaded response for {archive.name} is incomplete or not a ZIP archive.")


def download_crop_dataset() -> Path:
    target = DATASETS / "crop_recommendation_real.csv"
    if target.exists():
        return target
    archive = DATASETS / ".downloads" / "crop-recommendation.zip"
    _download(CROP_SLUG, archive)
    try:
        with zipfile.ZipFile(archive) as source:
            member = next(
                (name for name in source.namelist() if PurePosixPath(name).name.lower() == "crop_recommendation.csv"),
                None,
            )
            if not member:
                raise RuntimeError("Crop dataset archive does not contain Crop_recommendation.csv.")
            temporary = target.with_suffix(".csv.part")
            with source.open(member) as input_file, temporary.open("wb") as output_file:
                shutil.copyfileobj(input_file, output_file)
        import pandas as pd

        columns = set(pd.read_csv(temporary, nrows=1).columns)
        if not REQUIRED_CROP_COLUMNS.issubset(columns):
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Crop dataset columns mismatch: {sorted(columns)}")
        temporary.replace(target)
    finally:
        archive.unlink(missing_ok=True)
    return target


def _safe_zip_target(root: Path, member: str) -> Path:
    parts = PurePosixPath(member).parts
    if PurePosixPath(member).is_absolute() or any(part in ("..", "") for part in parts):
        raise RuntimeError(f"Unsafe path in dataset archive: {member}")
    path = root.joinpath(*parts)
    if root.resolve() not in path.resolve().parents and path.resolve() != root.resolve():
        raise RuntimeError(f"Unsafe path in dataset archive: {member}")
    return path


def download_plantvillage_dataset() -> Path:
    target = DATASETS / "PlantVillage"
    marker = target / ".download_complete"
    if marker.is_file():
        return target
    archive = DATASETS / ".downloads" / "plantvillage.zip"
    _download_url(PLANTVILLAGE_URL, archive)
    target.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as source:
            for member in source.infolist():
                if member.is_dir():
                    continue
                destination = _safe_zip_target(target, member.filename)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with source.open(member) as input_file, destination.open("wb") as output_file:
                    shutil.copyfileobj(input_file, output_file)
        marker.write_text(
            "Source: https://huggingface.co/datasets/mohanty/PlantVillage\n"
            "Dataset license: CC BY-SA 3.0 per the dataset card.\n",
            encoding="utf-8",
        )
    finally:
        archive.unlink(missing_ok=True)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "dataset",
        choices=("crop", "plantvillage", "all"),
        nargs="?",
        default="all",
    )
    args = parser.parse_args()
    tasks = []
    if args.dataset in ("crop", "all"):
        tasks.append(("crop recommendation", download_crop_dataset))
    if args.dataset in ("plantvillage", "all"):
        tasks.append(("PlantVillage leaf images", download_plantvillage_dataset))
    try:
        for name, action in tasks:
            print(f"Downloading {name}...")
            print(f"Saved to: {action()}")
    except Exception as exc:
        print(f"Dataset download failed: {exc}", file=sys.stderr)
        return 1
    print(
        "Review the dataset source license and attribution before redistribution. "
        "See data/datasets/dataset_info.json."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
