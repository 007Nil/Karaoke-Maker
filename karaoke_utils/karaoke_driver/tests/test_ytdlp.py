"""Tests for the yt-dlp wrapper: cookies handling and error messages."""
import logging
import os
import shutil
import stat
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import modules.ytdlp as ytdlp

LINK = "https://www.youtube.com/watch?v=x"
SECRET = "dummy-secret-value"
VALID = [
    f".youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\t{SECRET}",
    f"#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t0\tHSID\t{SECRET}",
]
MALFORMED = [
    f".youtube.com TRUE / TRUE 1999999999 SID {SECRET}",               # spaces, not tabs
    f".youtube.com\tFALSE\t/\tTRUE\t1999999999\tSID\t{SECRET}",        # contradictory domain flag
    f".youtube.com\tTRUE\t/\tTRUE\t{SECRET}\tSID\tx",                  # bad expiry date
]
BOT_ERROR = ("WARNING: first\nERROR: [youtube] x: Sign in to confirm you\u2019re not a bot. "
             "Use --cookies-from-browser or --cookies for the authentication.")


@pytest.fixture
def cookies_file(tmp_path, monkeypatch):
    path = tmp_path / "cookies.txt"
    monkeypatch.setenv("YOUTUBE_COOKIES_FILE", str(path))
    return path


def _write(path, lines, newline="\n"):
    path.write_bytes(newline.join(["# Netscape HTTP Cookie File", "", *lines, ""]).encode())


def _result(returncode=0, stderr=""):
    return MagicMock(returncode=returncode, stdout="out", stderr=stderr)


@pytest.mark.parametrize("value", [None, ""])
def test_no_cookies_by_default(value, monkeypatch):
    monkeypatch.delenv("YOUTUBE_COOKIES_FILE", raising=False)
    if value is not None:
        monkeypatch.setenv("YOUTUBE_COOKIES_FILE", value)
    with patch("modules.ytdlp.subprocess.run", return_value=_result()) as run:
        assert ytdlp.run(["--opt"], LINK) == "out"
    assert run.call_args[0][0] == [
        "yt-dlp", "--no-playlist", "--js-runtimes", "deno", "--opt", "--", LINK]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("returncode", [0, 1])
def test_ytdlp_gets_a_private_copy_that_is_deleted(cookies_file, newline, returncode):
    _write(cookies_file, VALID + MALFORMED, newline)
    original = cookies_file.read_bytes()
    seen = {}

    def fake_run(command, **_kwargs):
        copy = seen["copy"] = Path(command[command.index("--cookies") + 1])
        seen["lines"] = copy.read_text().splitlines()
        seen["mode"] = stat.S_IMODE(os.stat(copy.parent).st_mode)
        copy.write_text("changed by yt-dlp")
        return _result(returncode)

    with patch("modules.ytdlp.subprocess.run", side_effect=fake_run):
        try:
            ytdlp.run([], LINK)
        except ytdlp.YtDlpError:
            assert returncode == 1

    assert seen["lines"] == ["# Netscape HTTP Cookie File", *VALID]
    assert seen["mode"] == 0o700
    assert not seen["copy"].parent.exists()
    assert cookies_file.read_bytes() == original


@pytest.mark.parametrize("content", [
    None, b"", b'[{"value": "dummy-secret-value"}]', b"\xff" + SECRET.encode(), "\n".join(MALFORMED).encode()])
def test_unusable_cookies_file_is_explained_without_its_contents(cookies_file, content, caplog):
    if content is not None:
        cookies_file.write_bytes(content)
    with patch("modules.ytdlp.subprocess.run") as run, pytest.raises(ytdlp.YtDlpError) as error:
        ytdlp.run([], LINK)
    run.assert_not_called()
    assert "cookies file" in str(error.value)
    logging.getLogger("test").error("logged", exc_info=error.value)
    assert SECRET not in caplog.text


@pytest.mark.skipif(not shutil.which("yt-dlp"), reason="yt-dlp not installed")
def test_real_ytdlp_reads_the_copy_without_printing_cookies(cookies_file):
    """file: links are refused after the cookies are loaded, without using the network."""
    _write(cookies_file, VALID + MALFORMED)
    with patch("modules.ytdlp.subprocess.run", wraps=subprocess.run) as run, \
         pytest.raises(ytdlp.YtDlpError) as error:
        ytdlp.run([], "file:///nothing")
    assert "--cookies" in run.call_args[0][0]
    assert "file://" in str(error.value)
    assert SECRET not in str(error.value) and "cookie" not in str(error.value).lower()


def test_bot_check_message(monkeypatch, caplog):
    monkeypatch.delenv("YOUTUBE_COOKIES_FILE", raising=False)
    with patch("modules.ytdlp.subprocess.run", return_value=_result(1, BOT_ERROR)), \
         pytest.raises(ytdlp.YtDlpError) as error:
        ytdlp.run([], LINK)
    assert str(error.value) == ytdlp.BOT_CHECK_MESSAGE
    assert BOT_ERROR in caplog.text  # everything stays in the logs


def test_bot_check_message_with_cookies(cookies_file):
    _write(cookies_file, VALID)
    with patch("modules.ytdlp.subprocess.run", return_value=_result(1, BOT_ERROR)), \
         pytest.raises(ytdlp.YtDlpError) as error:
        ytdlp.run([], LINK)
    assert str(error.value) == ytdlp.BOT_CHECK_WITH_COOKIES_MESSAGE


def test_other_errors_are_shown(monkeypatch):
    monkeypatch.delenv("YOUTUBE_COOKIES_FILE", raising=False)
    with patch("modules.ytdlp.subprocess.run", return_value=_result(1, "ERROR: Video unavailable")), \
         pytest.raises(ytdlp.YtDlpError, match="Video unavailable"):
        ytdlp.run([], LINK)


def test_warnings_are_not_shown_to_the_user(monkeypatch, caplog):
    monkeypatch.delenv("YOUTUBE_COOKIES_FILE", raising=False)
    stderr = "WARNING: noise\nERROR: Video unavailable\n"
    with patch("modules.ytdlp.subprocess.run", return_value=_result(1, stderr)), \
         pytest.raises(ytdlp.YtDlpError) as error:
        ytdlp.run([], LINK)
    assert str(error.value) == "yt-dlp failed: ERROR: Video unavailable"
    assert "WARNING: noise" in caplog.text
