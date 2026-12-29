from __future__ import annotations

import os
from pathlib import Path

import run_webapp


def test_main_loads_dotenv_before_starting_server(
    tmp_path: Path, monkeypatch
) -> None:
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "AGRIPILOT_HOST=127.0.0.1\nAGRIPILOT_PORT=8765\nAPP_ENV=production\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(run_webapp, "DOTENV_PATH", dotenv_file)
    for key in ("AGRIPILOT_HOST", "AGRIPILOT_PORT", "APP_ENV"):
        monkeypatch.delenv(key, raising=False)

    server_options = {}
    monkeypatch.setattr(run_webapp, "_local_ip", lambda: "127.0.0.1")
    monkeypatch.setattr(
        run_webapp.uvicorn,
        "run",
        lambda app, **kwargs: server_options.update(kwargs),
    )

    run_webapp.main()

    assert server_options["host"] == "127.0.0.1"
    assert server_options["port"] == 8765
    assert os.environ["APP_ENV"] == "production"
