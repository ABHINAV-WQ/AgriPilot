"""Internet connectivity checks used before starting AgriPilot."""

from __future__ import annotations

import requests


_CHECKS = (
    ("https://www.google.com/generate_204", 204, None),
    ("https://www.cloudflare.com/cdn-cgi/trace", 200, "ip="),
)


def has_internet_connection() -> bool:
    """Return whether an external HTTPS connectivity endpoint is reachable."""
    for url, expected_status, expected_marker in _CHECKS:
        try:
            response = requests.get(url, timeout=(2, 3))
        except requests.RequestException:
            continue

        if response.status_code != expected_status:
            continue
        if expected_marker is None or expected_marker in response.text:
            return True
    return False
