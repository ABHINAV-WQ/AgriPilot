"""Generate clearly marked, unreviewed UI translation drafts."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.languages import LANGUAGES
from tools.check_translations import PLACEHOLDER_PATTERN, audit_translation_files

TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
LANGUAGES_URL = "https://translate.googleapis.com/translate_a/l"
MARKER_PATTERN = re.compile(r"@@(\d{4})@@")
STATUS_PATH = ROOT / "translations" / "translation_status.json"
PROVIDER_LANGUAGE_CODES = {"kok": "gom", "mni": "mni-Mtei"}


def _provider_language_code(language_code: str) -> str:
    return PROVIDER_LANGUAGE_CODES.get(language_code, language_code)


def _supported_language_codes() -> set[str]:
    response = requests.get(
        LANGUAGES_URL,
        params={"client": "gtx", "hl": "en"},
        timeout=(10, 30),
    )
    response.raise_for_status()
    payload = response.json()
    supported = payload.get("sl")
    if not isinstance(supported, dict):
        raise RuntimeError("Translation service returned an invalid language list.")
    return set(supported)


def _translate_single_string(text: str, language_code: str) -> str:
    response = requests.get(
        TRANSLATE_URL,
        params={
            "client": "gtx",
            "sl": "en",
            "tl": _provider_language_code(language_code),
            "dt": "t",
            "q": text,
        },
        timeout=(10, 60),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        raise RuntimeError(f"Translation service returned an invalid response for {language_code}.")
    translated = "".join(
        segment[0]
        for segment in payload[0]
        if isinstance(segment, list) and segment and isinstance(segment[0], str)
    ).strip()
    if not translated:
        raise RuntimeError(f"Translation service returned an empty string for {language_code}.")
    return translated


def _translate_bundle(source: Dict[str, str], language_code: str) -> Dict[str, str]:
    keys = list(source)
    text = "\n".join(
        f"@@{index:04d}@@ {source[key]}" for index, key in enumerate(keys)
    )
    response = requests.get(
        TRANSLATE_URL,
        params={
            "client": "gtx",
            "sl": "en",
            "tl": _provider_language_code(language_code),
            "dt": "t",
            "q": text,
        },
        timeout=(10, 90),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        raise RuntimeError(f"Translation service returned an invalid response for {language_code}.")

    translated_by_index: Dict[int, str] = {}
    for segment in payload[0]:
        if not isinstance(segment, list) or not segment or not isinstance(segment[0], str):
            continue
        translated_segment = segment[0]
        marker = MARKER_PATTERN.search(translated_segment)
        if marker:
            index = int(marker.group(1))
            if index >= len(keys) or index in translated_by_index:
                raise RuntimeError(f"Translation markers were invalid for {language_code}.")
            translated_by_index[index] = translated_segment[marker.end():].strip()

    expected_indexes = set(range(len(keys)))
    missing = sorted(expected_indexes - set(translated_by_index))
    for index in missing:
        translated_by_index[index] = _translate_single_string(
            source[keys[index]], language_code
        )

    translated = {
        key: translated_by_index[index].strip()
        for index, key in enumerate(keys)
    }
    if any(not value for value in translated.values()):
        raise RuntimeError(f"Translation service returned empty strings for {language_code}.")

    for key, source_value in source.items():
        if sorted(PLACEHOLDER_PATTERN.findall(source_value)) != sorted(
            PLACEHOLDER_PATTERN.findall(translated[key])
        ):
            raise RuntimeError(f"Translation changed formatting placeholders: {language_code}/{key}")
    return translated


def _write_json(path: Path, payload: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def draft_translations(language_codes: Iterable[str] | None = None) -> Dict[str, object]:
    source_path = ROOT / "translations" / "en.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(source, dict) or not source or any(
        not isinstance(key, str) or not isinstance(value, str) for key, value in source.items()
    ):
        raise RuntimeError("English translation source must be a non-empty string-to-string JSON object.")

    supported = _supported_language_codes()
    current_report = audit_translation_files(ROOT / "translations")["languages"]
    if language_codes is None:
        selected = [
            code for code in LANGUAGES
            if code != "en"
            and _provider_language_code(code) in supported
            and code in current_report
            and current_report[code]["coverage_pct"] < 100
        ]
    else:
        selected = list(dict.fromkeys(language_codes))
    unsupported = [
        code for code in selected
        if code not in LANGUAGES or _provider_language_code(code) not in supported
    ]
    if unsupported:
        raise ValueError(f"Unsupported translation language codes: {', '.join(unsupported)}")
    if "en" in selected:
        raise ValueError("English is the source language and cannot be drafted as a translation.")

    for code in selected:
        translated = _translate_bundle(source, code)
        _write_json(ROOT / "translations" / f"{code}.json", translated)
        print(f"Drafted {code}: {len(translated)} keyed strings (unreviewed).", flush=True)
        time.sleep(0.25)

    previously_drafted: List[str] = []
    if STATUS_PATH.is_file():
        previous_status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        prior_codes = previous_status.get("translated_languages", [])
        if isinstance(prior_codes, list):
            previously_drafted = [code for code in prior_codes if code in LANGUAGES]

    status = {
        "status": "machine_translation_drafts_unreviewed",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "Google Translate web endpoint (keyless, unofficial)",
        "source_language": "en",
        "translated_languages": sorted(set(previously_drafted) | set(selected)),
        "provider_language_codes": {
            code: _provider_language_code(code)
            for code in sorted(set(previously_drafted) | set(selected))
            if code in PROVIDER_LANGUAGE_CODES
        },
        "not_supported_by_provider": sorted(
            code for code in LANGUAGES
            if code != "en" and _provider_language_code(code) not in supported
        ),
        "review_required_before_agricultural_use": True,
        "warning": (
            "Machine-generated UI text has not been reviewed by native speakers. "
            "This status does not certify translation quality or complete localization "
            "of hard-coded interface text."
        ),
    }
    _write_json(STATUS_PATH, status)
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--languages",
        nargs="+",
        choices=sorted(LANGUAGES),
        help="Language codes to draft; by default drafts incomplete provider-supported bundles.",
    )
    args = parser.parse_args()
    try:
        status = draft_translations(args.languages)
    except (OSError, requests.RequestException, ValueError, RuntimeError) as exc:
        print(f"Translation drafting failed: {exc}", file=sys.stderr)
        return 1
    print(f"Status saved to {STATUS_PATH}")
    print(f"Provider-unsupported language codes: {', '.join(status['not_supported_by_provider'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
