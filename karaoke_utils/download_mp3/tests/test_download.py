import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

import ytdlp
from main import app, _jobs

client = TestClient(app)

YOUTUBE_URL = "https://www.youtube.com/watch?v=test123"


@pytest.fixture(autouse=True)
def _no_cookies(monkeypatch):
    monkeypatch.delenv("YOUTUBE_COOKIES_FILE", raising=False)


def _reset_jobs():
    _jobs.clear()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200


def _download(title="My Song", **result):
    _reset_jobs()
    with patch("ytdlp.subprocess.run", return_value=MagicMock(stdout="", **result)) as run:
        response = client.post("/download", json={"video_url": YOUTUBE_URL, "video_title": title})
    assert response.status_code == 200
    return client.get(f"/status/{response.json()['job_id']}").json(), run.call_args[0][0]


def test_download_success():
    status, command = _download(returncode=0, stderr="")
    assert status["status"] == "done"
    assert command[command.index("--audio-format") + 1] == "mp3"
    assert command[-2:] == ["--", YOUTUBE_URL]
    assert "--cookies" not in command
    assert "--no-check-certificate" not in command  # login cookies need a verified connection


@pytest.mark.skipif(not shutil.which("yt-dlp"), reason="yt-dlp not installed")
@pytest.mark.parametrize("title", ["My Song", "100% Love %(id)s", "???", "গান " * 60])
def test_ytdlp_writes_the_file_we_serve(title):
    status, command = _download(title=title, returncode=0, stderr="")
    template = command[command.index("-o") + 1]
    name = subprocess.run(
        ["yt-dlp", "--ignore-config", "--load-info-json", "-", "--skip-download", "--print", "filename", "-o", template],
        input='{"id": "x", "title": "t", "ext": "mp3", "url": "http://localhost/x.mp3", "extractor": "generic"}',
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert name == _jobs[status["job_id"]]["path"]
    assert 4 < len(Path(name).name.encode()) <= 210


def test_download_uses_the_configured_cookies(tmp_path, monkeypatch):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text(".youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tdummy\n")
    monkeypatch.setenv("YOUTUBE_COOKIES_FILE", str(cookies))
    status, command = _download(returncode=0, stderr="")
    assert status["status"] == "done"
    copy = Path(command[command.index("--cookies") + 1])
    assert copy != cookies and not copy.exists()


def test_bot_check_is_explained():
    status, _ = _download(returncode=1, stderr="ERROR: Sign in to confirm you\u2019re not a bot.")
    assert status["error"] == ytdlp.BOT_CHECK_MESSAGE


def test_ytdlp_module_matches_the_karaoke_driver_copy():
    ours = Path(ytdlp.__file__)
    theirs = ours.parent.parent / "karaoke_driver/modules/ytdlp.py"
    if not theirs.exists():
        pytest.skip("karaoke_driver is not next to this service")
    assert ours.read_text() == theirs.read_text()


def test_download_ytdlp_failure():
    status, _ = _download(returncode=1, stderr="video unavailable")
    assert status["status"] == "error"
    assert "video unavailable" in status["error"]


@pytest.mark.skipif(not shutil.which("yt-dlp"), reason="yt-dlp not installed")
def test_ytdlp_accepts_all_our_options():
    """yt-dlp must get past option parsing (it once rejected an invented flag)."""
    _, command = _download(returncode=0, stderr="")
    result = subprocess.run([*command[:-2], "--version"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("link", ["--exec=whoami", "file:///etc/passwd", "https://youtube.com.evil.com/x"])
def test_download_rejects_other_links(link):
    assert client.post("/download", json={"video_url": link}).status_code == 400


def test_save_stays_inside_the_output_folder(tmp_path, monkeypatch):
    song = tmp_path / "song.mp3"
    song.write_bytes(b"ID3")
    _jobs["save_job"] = {"status": "done", "path": str(song), "error": None}
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("HOST_OUTPUT_DIR", "/home/me/Karaoke/MP3")

    ok = client.post("/save/save_job", json={"sub_path": "mix"})
    assert ok.json() == {"saved_to": "/home/me/Karaoke/MP3/mix/song.mp3"}
    assert (tmp_path / "out/mix/song.mp3").exists()
    for bad in ("../out-evil", "/etc", "../.."):
        assert client.post("/save/save_job", json={"sub_path": bad}).status_code == 400


def test_get_file_not_found():
    response = client.get("/file/nonexistent_job_id")
    assert response.status_code == 404


def test_get_file_job_error():
    _jobs["err_job"] = {"status": "error", "path": None, "error": "download failed"}
    response = client.get("/file/err_job")
    assert response.status_code == 500


def test_get_file_not_ready():
    _jobs["pending_job"] = {"status": "downloading", "path": None, "error": None}
    response = client.get("/file/pending_job")
    assert response.status_code == 409


def test_get_file_success(tmp_path):
    fake_mp3 = tmp_path / "song.mp3"
    fake_mp3.write_bytes(b"ID3data")
    _jobs["done_job"] = {"status": "done", "path": str(fake_mp3), "error": None}

    response = client.get("/file/done_job")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
