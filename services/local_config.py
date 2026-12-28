"""Load optional local environment settings without overriding process values."""

from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_local_env(path: Path = PROJECT_ROOT / ".env") -> None:
    """Load KEY=VALUE pairs from a local .env file using only the standard library."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value and value[0:1] in ("'", '"') and value[-1:] == value[0:1]:
            value = value[1:-1]
        if key and key.replace("_", "").isalnum() and key not in os.environ:
            os.environ[key] = value
