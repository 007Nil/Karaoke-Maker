import logging
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import modules.ytdlp as ytdlp

logger = logging.getLogger(__name__)

YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be",
}


def _host(link: str) -> str:
    try:
        parts = urlsplit(link)
        return (parts.hostname or "") if parts.scheme in ("http", "https") else ""
    except ValueError:
        return ""


def is_youtube_link(link: str) -> bool:
    return _host(link) in YOUTUBE_HOSTS


def download_audio(link: str, tmp_dir: str) -> str:
    """Download only the audio track as raw.<ext>, and return the title.

    One yt-dlp run does both: every run is a new YouTube session, and more
    sessions make a bot check more likely.
    """
    title = ytdlp.run([
        "--no-simulate", "--print", "%(title)s",
        "-f", "bestaudio/best",
        "-o", os.path.join(tmp_dir, "raw.%(ext)s"),
    ], link).strip()
    logger.info("Downloaded audio to %s", tmp_dir)
    return title


def extract_audio(tmp_dir: str) -> None:
    """Extract the audio track from the downloaded raw.* file → original.mp3."""
    src = next((str(path) for path in Path(tmp_dir).glob("raw.*")), None)
    if not src:
        raise RuntimeError("The download produced no file")
    dst = os.path.join(tmp_dir, "original.mp3")
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", src, "-vn", "-ar", "44100", "-ac", "2", "-b:a", "192k", dst],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed: {result.stderr[-300:]}")
    logger.info("Extracted audio to %s", dst)
