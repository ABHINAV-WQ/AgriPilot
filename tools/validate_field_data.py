"""Validate field-collected CSV observations before model validation or retraining.

Checks required columns matching `data/validation_templates/`, missing values,
exact duplicates, numeric bounds, valid labels, and group-column coverage so
splits can avoid plant/location leakage.

Usage:
    python tools/validate_field_data.py crop path/to/crop_field_observations.csv
    python tools/validate_field_data.py disease-risk path/to/disease_risk_observations.csv
    python tools/validate_field_data.py leaf path/to/leaf_disease_observations.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple


SCHEMAS: Dict[str, Dict[str, Any]] = {
    "crop": {
        "required": ("N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"),
        "numeric_bounds": {
            "N": (0.0, 1000.0),
            "P": (0.0, 300.0),
            "K": (0.0, 1000.0),
            "temperature": (-5.0, 55.0),
            "humidity": (0.0, 100.0),
            "ph": (2.0, 12.0),
            "rainfall": (0.0, 5000.0),
        },
        "group_cols": ("district", "state", "region", "region_group", "location_group"),
    },
    "disease-risk": {
        "required": (
            "temperature",
            "humidity",
            "rainfall",
            "previous_occurrence",
            "crop_key",
            "growth_stage",
            "risk_level",
        ),
        "numeric_bounds": {
            "temperature": (-5.0, 55.0),
            "humidity": (0.0, 100.0),
            "rainfall": (0.0, 1000.0),
            "previous_occurrence": (0.0, 1.0),
        },
        "allowed_values": {"risk_level": {"low", "medium", "high"}},
        "group_cols": ("district", "state", "location_group"),
    },
    "leaf": {
        "required": (
            "image_path",
            "plant_group",
            "location_group",
            "crop_key",
            "confirmed_class",
            "label_source",
            "review_status",
        ),
        "numeric_bounds": {},
        "group_cols": ("plant_group", "location_group"),
    },
}


def validate_csv(kind: str, csv_path: Path | str) -> Dict[str, Any]:
    if kind not in SCHEMAS:
        raise ValueError(f"Unknown dataset kind '{kind}'. Expected one of: {', '.join(SCHEMAS)}.")
    spec = SCHEMAS[kind]
    path = Path(csv_path)
    errors: List[str] = []
    warnings: List[str] = []

    if not path.exists():
        return {"ok": False, "kind": kind, "path": str(path), "rows": 0, "errors": [f"File not found: {path}"], "warnings": []}

    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        missing_cols = [c for c in spec["required"] if c not in headers]
        if missing_cols:
            return {
                "ok": False,
                "kind": kind,
                "path": str(path),
                "rows": 0,
                "errors": [f"Missing required columns: {', '.join(missing_cols)}"],
                "warnings": [],
            }
        rows = list(reader)

    if not rows:
        warnings.append("CSV has valid headers but 0 observation rows (template only).")
        return {"ok": False, "kind": kind, "path": str(path), "rows": 0, "errors": ["No observation rows found."], "warnings": warnings}

    seen: set[Tuple[str, ...]] = set()
    dup_count = 0
    null_count = 0
    range_errors = 0
    label_errors = 0
    allowed = spec.get("allowed_values", {})

    for idx, row in enumerate(rows, start=2):
        key = tuple((row.get(c) or "").strip() for c in spec["required"])
        if key in seen:
            dup_count += 1
        seen.add(key)

        for col in spec["required"]:
            raw = (row.get(col) or "").strip()
            if not raw:
                null_count += 1
                continue
            if col in spec["numeric_bounds"]:
                lo, hi = spec["numeric_bounds"][col]
                try:
                    val = float(raw)
                except ValueError:
                    range_errors += 1
                    errors.append(f"Row {idx}: column '{col}' is not numeric ('{raw}').")
                    continue
                if not (lo <= val <= hi):
                    range_errors += 1
                    errors.append(f"Row {idx}: column '{col}'={val} outside valid range [{lo}, {hi}].")
            if col in allowed and raw.lower() not in allowed[col]:
                label_errors += 1
                errors.append(f"Row {idx}: column '{col}'='{raw}' not in {sorted(allowed[col])}.")

    if null_count:
        errors.append(f"Found {null_count} missing required cell(s).")
    if dup_count:
        warnings.append(f"Found {dup_count} exact duplicate row(s) on required columns.")

    present_groups = [g for g in spec["group_cols"] if g in headers]
    if not present_groups:
        warnings.append(
            f"No group column ({', '.join(spec['group_cols'])}) found; split evaluation may leak near-duplicates."
        )
    else:
        for g in present_groups:
            uniq = len({(r.get(g) or "").strip() for r in rows if (r.get(g) or "").strip()})
            if uniq < 2:
                warnings.append(f"Group column '{g}' has fewer than 2 distinct groups ({uniq}); cannot form grouped train/test split.")

    return {
        "ok": len(errors) == 0,
        "kind": kind,
        "path": str(path),
        "rows": len(rows),
        "duplicate_rows": dup_count,
        "missing_cells": null_count,
        "range_errors": range_errors,
        "label_errors": label_errors,
        "errors": errors[:25],
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate field-collected AgriPilot observation CSV files.")
    parser.add_argument("kind", choices=tuple(SCHEMAS.keys()))
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--json", action="store_true", help="Emit JSON report.")
    args = parser.parse_args()

    report = validate_csv(args.kind, args.csv_path)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"[{status}] {report['kind']} ({report['rows']} rows): {report['path']}")
        for err in report["errors"]:
            print(f"  ERROR: {err}")
        for warn in report["warnings"]:
            print(f"  WARN:  {warn}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
