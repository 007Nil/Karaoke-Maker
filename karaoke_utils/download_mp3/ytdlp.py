"""Run yt-dlp, with the user's YouTube cookies if they configured any.

The two services are built separately, so this file exists twice. Keep
download_mp3/ytdlp.py and karaoke_driver/modules/ytdlp.py identical.
"""
import contextlib
import logging
import os
import re
import subprocess
import tempfile

logger = logging.getLogger(__name__)

BOT_CHECK = re.compile(r"confirm you.{1,3}re not a bot", re.IGNORECASE)
BOT_CHECK_MESSAGE = (
    "YouTube refused the download because it suspects a bot. This is often temporary: "
    "wait a few minutes and try again. If it keeps happening, see "
    '"If YouTube refuses the download" in the README.'
)
BOT_CHECK_WITH_COOKIES_MESSAGE = (
    "YouTube refused the download even with your cookies file, which may have expired. "
    "Wait a few minutes and try again, or export a new file as described in the README."
)


class YtDlpError(RuntimeError):
    """The message is meant for the user."""


def _is_cookie(line: str) -> bool:
    fields = line.removeprefix("#HttpOnly_").split("\t")
    return (
        len(fields) == 7
        and not fields[0].startswith(("#", "$"))
        and (fields[1] == "TRUE") == fields[0].startswith(".")
        and re.fullmatch(r"(\d+(\.\d+)?)?", fields[4]) is not None
    )


@contextlib.contextmanager
def _cookie_args():
    """Give yt-dlp a private copy of the cookies file, because it writes to it.

    Only valid entries are copied: yt-dlp prints the ones it cannot read, which
    would put login cookies in the logs.
    """
    source = os.environ.get("YOUTUBE_COOKIES_FILE")
    if not source:
        yield []
        return
    try:
        with open(source, encoding="utf-8") as file:
            cookies = [line for line in file.read().splitlines() if _is_cookie(line)]
    except (OSError, UnicodeDecodeError):
        # "from None" because a decoding error contains the file's contents
        raise YtDlpError("The YouTube cookies file could not be read. Check YOUTUBE_COOKIES_FILE.") from None
    if not cookies:
        raise YtDlpError("The YouTube cookies file has no cookies in the Netscape format. "
                         "Export it again as described in the README.")

    # Prefer memory over disk, so that a crash cannot leave a copy behind
    memory = "/dev/shm" if os.path.isdir("/dev/shm") else None
    with tempfile.TemporaryDirectory(prefix="cookies_", dir=memory) as private_dir:
        copy = os.path.join(private_dir, "cookies.txt")
        with open(copy, "w", encoding="utf-8") as file:
            file.write("\n".join(["# Netscape HTTP Cookie File", *cookies, ""]))
        yield ["--cookies", copy]


def run(options: list[str], link: str) -> str:
    """Run yt-dlp for one link and return its output. Raises YtDlpError."""
    with _cookie_args() as cookie_args:
        result = subprocess.run(
            ["yt-dlp", "--no-playlist", "--js-runtimes", "deno", *cookie_args, *options, "--", link],
            capture_output=True,
            text=True,
        )
    if result.returncode == 0:
        if result.stderr.strip():
            logger.warning("yt-dlp warnings:\n%s", result.stderr)
        return result.stdout

    logger.error("yt-dlp failed (exit code %d):\n%s", result.returncode, result.stderr)
    if BOT_CHECK.search(result.stderr):
        raise YtDlpError(BOT_CHECK_WITH_COOKIES_MESSAGE if cookie_args else BOT_CHECK_MESSAGE)
    # Warnings are only for the log
    errors = "\n".join(line for line in result.stderr.splitlines() if line.startswith("ERROR:"))
    raise YtDlpError(f"yt-dlp failed: {(errors or result.stderr.strip())[-500:] or 'no error output'}")
