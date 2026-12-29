"""Unit tests for individual karaoke_driver modules."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import modules.youtube as ytube


# ── youtube.py ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("link,valid", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("https://youtu.be/dQw4w9WgXcQ", True),
    ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("https://youtube.com.evil.com/watch?v=dQw4w9WgXcQ", False),
    ("file:///etc/passwd", False),
    ("--exec=whoami", False),
    ("http://[bad", False),
])
def test_link_checks(link, valid):
    assert ytube.is_youtube_link(link) is valid


@patch("modules.ytdlp.subprocess.run")
def test_download_audio_does_not_request_video(mock_run, tmp_path):
    mock_run.return_value = MagicMock(returncode=0, stdout="My Song\n", stderr="")
    assert ytube.download_audio("https://music.youtube.com/watch?v=x", str(tmp_path)) == "My Song"
    mock_run.assert_called_once()  # title and audio come from a single YouTube session
    command = mock_run.call_args[0][0]
    assert command[command.index("-f") + 1] == "bestaudio/best"
    assert command[-2:] == ["--", "https://music.youtube.com/watch?v=x"]


@patch("modules.youtube.subprocess.run")
def test_extract_audio_accepts_any_downloaded_format(mock_run, tmp_path):
    (tmp_path / "raw.webm").write_bytes(b"x")
    mock_run.return_value = MagicMock(returncode=0, stderr="")
    ytube.extract_audio(str(tmp_path))
    assert str(tmp_path / "raw.webm") in mock_run.call_args[0][0]


# ── vocal_remover.py ──────────────────────────────────────────────────────────

def _fake_demucs(*stems):
    def run(command, **_kwargs):
        out = Path(command[command.index("-o") + 1]) / "htdemucs" / "original"
        out.mkdir(parents=True)
        for stem in stems:
            (out / f"{stem}.wav").write_bytes(b"RIFF")
        return MagicMock(returncode=0, stdout="", stderr="")
    return run


def test_separate_returns_both_stems(tmp_path):
    vr = pytest.importorskip("modules.vocal_remover")
    with patch("modules.vocal_remover.subprocess.run", side_effect=_fake_demucs("no_vocals", "vocals")) as run:
        music, vocals = vr.separate(str(tmp_path))
    assert music.endswith("/no_vocals.wav") and vocals.endswith("/vocals.wav")
    command = run.call_args[0][0]
    assert command[command.index("--clip-mode") + 1] == "clamp"


def test_separate_fails_without_vocals(tmp_path):
    vr = pytest.importorskip("modules.vocal_remover")
    with patch("modules.vocal_remover.subprocess.run", side_effect=_fake_demucs("no_vocals")):
        with pytest.raises(RuntimeError, match="expected two stems"):
            vr.separate(str(tmp_path))
