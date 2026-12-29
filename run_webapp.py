"""Launch the unified cross-platform Agripilot app (FastAPI + Installable PWA)."""

from __future__ import annotations

import os
import socket
from pathlib import Path

from dotenv import load_dotenv

import uvicorn

DOTENV_PATH = Path(__file__).resolve().with_name(".env")


def _local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    load_dotenv(dotenv_path=DOTENV_PATH)
    host = os.getenv("AGRIPILOT_HOST", "0.0.0.0")
    port = int(os.getenv("AGRIPILOT_PORT", "8000"))
    ip = _local_ip()
    print(f"Agripilot PWA starting:")
    print(f"  Desktop (install via Chrome/Edge): http://127.0.0.1:{port}")
    print(f"  Phone / LAN (same Wi-Fi):          http://{ip}:{port}")
    print("  Note: Android/iOS install prompts require HTTPS (except localhost).")
    uvicorn.run("webapp.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
