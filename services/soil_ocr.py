"""Optional Soil-Report Text Extraction (Draft Helper Only).

Supports:
  - Digital PDFs when `pypdf` or `pymupdf` (`fitz`) is installed
  - Scanned report images when `pytesseract` (+ Tesseract binary) is installed

Always treats extracted values as UNVERIFIED DRAFTS requiring manual
confirmation against the official laboratory Soil Health Card before saving.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any, Dict, Tuple


def ocr_capabilities() -> Dict[str, Any]:
    has_pypdf = importlib.util.find_spec("pypdf") is not None
    has_fitz = importlib.util.find_spec("fitz") is not None
    has_tesseract = importlib.util.find_spec("pytesseract") is not None
    return {
        "pdf_text_available": has_pypdf or has_fitz,
        "image_ocr_available": has_tesseract,
        "pdf_backend": "pypdf" if has_pypdf else ("pymupdf" if has_fitz else None),
        "install_hint": (
            "Install optional packages for draft extraction: "
            "pip install pypdf pytesseract (plus Tesseract-OCR system binary)."
        ),
    }


_FIELD_PATTERNS: Tuple[Tuple[str, str, float, float], ...] = (
    ("ph", r"\bpH\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)", 2.0, 12.0),
    ("ec", r"\bEC\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,3})?)", 0.0, 20.0),
    ("nitrogen", r"\b(?:Available\s+)?(?:Nitrogen|N)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,4}(?:\.\d{1,2})?)", 0.0, 1000.0),
    ("phosphorus", r"\b(?:Available\s+)?(?:Phosphorus|P2O5|P)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,3}(?:\.\d{1,2})?)", 0.0, 300.0),
    ("potassium", r"\b(?:Available\s+)?(?:Potassium|K2O|K)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,4}(?:\.\d{1,2})?)", 0.0, 1000.0),
    ("organic_carbon", r"\b(?:Organic\s+Carbon|OC)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d(?:\.\d{1,2})?)", 0.0, 5.0),
    ("sulphur", r"\b(?:Sulphur|Sulfur|S)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,3}(?:\.\d{1,2})?)", 0.0, 200.0),
    ("zinc", r"\b(?:Zinc|Zn)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)", 0.0, 20.0),
    ("boron", r"\b(?:Boron|B)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d(?:\.\d{1,2})?)", 0.0, 10.0),
    ("iron", r"\b(?:Iron|Fe)\b(?:\s*\([^)]*\))?\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)", 0.0, 50.0),
)


def parse_soil_report_text(text: str) -> Dict[str, float]:
    """Parse common Soil Health Card key-value pairs from plain text."""
    extracted: Dict[str, float] = {}
    for field, pattern, lo, hi in _FIELD_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        try:
            val = float(match.group(1))
        except ValueError:
            continue
        if lo <= val <= hi:
            extracted[field] = val
    return extracted


def extract_soil_report_draft(file_path: str | Path) -> Dict[str, Any]:
    """Attempt optional text extraction from a soil report PDF or image."""
    path = Path(file_path)
    if not path.exists():
        return {
            "ok": False,
            "values": {},
            "message": f"File not found: {path}",
            "verified": False,
        }

    caps = ocr_capabilities()
    suffix = path.suffix.lower()
    raw_text = ""

    if suffix == ".pdf":
        if not caps["pdf_text_available"]:
            return {
                "ok": False,
                "values": {},
                "message": "PDF text extraction library not installed. " + caps["install_hint"],
                "verified": False,
            }
        try:
            if caps["pdf_backend"] == "pypdf":
                from pypdf import PdfReader
                reader = PdfReader(str(path))
                raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            else:
                import fitz
                with fitz.open(str(path)) as doc:
                    raw_text = "\n".join(page.get_text() for page in doc)
        except Exception as exc:
            return {"ok": False, "values": {}, "message": f"PDF read failed: {exc}", "verified": False}
    elif suffix in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
        if not caps["image_ocr_available"]:
            return {
                "ok": False,
                "values": {},
                "message": "Image OCR (pytesseract) not installed. " + caps["install_hint"],
                "verified": False,
            }
        try:
            import shutil
            import pytesseract
            from PIL import Image
            if not shutil.which("tesseract"):
                for candidate in (
                    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
                    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
                ):
                    if candidate.exists():
                        pytesseract.pytesseract.tesseract_cmd = str(candidate)
                        break
            with Image.open(path) as img:
                raw_text = pytesseract.image_to_string(img)
        except Exception as exc:
            return {"ok": False, "values": {}, "message": f"OCR failed: {exc}", "verified": False}
    elif suffix == ".txt":
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    else:
        return {
            "ok": False,
            "values": {},
            "message": f"Unsupported file format: {suffix}. Enter values manually.",
            "verified": False,
        }

    values = parse_soil_report_text(raw_text)
    if not values:
        return {
            "ok": False,
            "values": {},
            "message": "No recognizable Soil Health Card numeric parameters found. Please enter values manually.",
            "verified": False,
        }
    return {
        "ok": True,
        "values": values,
        "message": (
            f"Extracted {len(values)} UNVERIFIED DRAFT value(s). "
            "Always confirm against the original laboratory report before saving."
        ),
        "verified": False,
    }
