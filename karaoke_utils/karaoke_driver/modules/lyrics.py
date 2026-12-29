"""Look up lyrics through the lyrics service."""
import logging
import os

import requests

logger = logging.getLogger(__name__)


def look_up(title: str) -> str:
    """Return the lyrics, or an empty string when there are none."""
    base_url = os.getenv("LYRICS_SERVICE_URL", "http://localhost:8004")
    try:
        response = requests.post(
            f"{base_url}/lyrics", json={"video_url": "", "title": title}, timeout=30
        )
        if response.status_code == 200:
            return response.json().get("lyrics", "").strip()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Lyrics lookup failed for %s: %s", title, exc)
    return ""
