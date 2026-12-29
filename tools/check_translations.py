"""Audit translation coverage and formatting consistency across language bundles."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, Mapping

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.languages import LANGUAGES

PLACEHOLDER_PATTERN = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")


def audit_translation_files(
    translations_dir: Path,
    languages: Mapping[str, object] = LANGUAGES,
) -> Dict[str, object]:
    """Return coverage and formatting errors without hiding missing translations."""
    errors = []
    bundles = {}
    for code in languages:
        path = translations_dir / f"{code}.json"
        if not path.is_file():
            errors.append(f"{path.name}: translation file is missing")
            continue
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: cannot read valid JSON ({exc})")
            continue
        if not isinstance(bundle, dict):
            errors.append(f"{path.name}: top-level JSON value must be an object")
            continue
        invalid_values = sorted(key for key, value in bundle.items() if not isinstance(value, str) or not value.strip())
        if invalid_values:
            errors.append(f"{path.name}: empty or non-string values for {', '.join(invalid_values)}")
        bundles[code] = bundle

    english = bundles.get("en")
    if not english:
        errors.append("en.json: usable English source strings are required")
        return {"languages": {}, "errors": errors}

    source_keys = set(english)
    language_reports = {}
    for code in languages:
        bundle = bundles.get(code)
        if bundle is None:
            continue
        missing = sorted(source_keys - set(bundle))
        extra = sorted(set(bundle) - source_keys)
        placeholder_errors = []
        for key in source_keys & set(bundle):
            source_value = english.get(key)
            translated_value = bundle.get(key)
            if not isinstance(source_value, str) or not isinstance(translated_value, str):
                continue
            source_placeholders = sorted(PLACEHOLDER_PATTERN.findall(source_value))
            translated_placeholders = sorted(PLACEHOLDER_PATTERN.findall(translated_value))
            if source_placeholders != translated_placeholders:
                placeholder_errors.append(key)
        coverage = round((len(source_keys) - len(missing)) / len(source_keys) * 100, 1)
        language_reports[code] = {
            "coverage_pct": coverage,
            "translated_keys": len(source_keys) - len(missing),
            "total_keys": len(source_keys),
            "missing_keys": missing,
            "extra_keys": extra,
            "placeholder_mismatches": placeholder_errors,
        }
        if placeholder_errors:
            errors.append(f"{code}.json: placeholder mismatch for {', '.join(placeholder_errors)}")

    return {"languages": language_reports, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.0,
        help="Fail if any translation is below this percentage; default reports gaps without failing.",
    )
    args = parser.parse_args()
    if not 0 <= args.min_coverage <= 100:
        parser.error("--min-coverage must be between 0 and 100")

    report = audit_translation_files(ROOT / "translations")
    failed = bool(report["errors"])
    for code, language_report in report["languages"].items():
        missing = language_report["missing_keys"]
        print(
            f"{code}: {language_report['coverage_pct']:.1f}% "
            f"({language_report['translated_keys']}/{language_report['total_keys']} keys); "
            f"missing={len(missing)}"
        )
        if language_report["coverage_pct"] < args.min_coverage:
            failed = True
            print(f"  below required coverage of {args.min_coverage:.1f}%")
        if missing:
            print(f"  missing keys: {', '.join(missing)}")
    for error in report["errors"]:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
