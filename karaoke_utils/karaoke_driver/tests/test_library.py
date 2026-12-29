"""Tests for the save folder and the library, using real ffmpeg and real files."""
import json
import os
import subprocess
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import library_api
import modules.library as library
import modules.settings as settings


@pytest.fixture(scope="session")
def sources(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sources")
    for name, hz in (("music", 440), ("vocals", 1000)):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"sine={hz}:d=2:r=44100",
                        "-ac", "2", str(folder / f"{name}.wav")], check=True)
    return folder


@pytest.fixture
def base(tmp_path, monkeypatch):
    folder = tmp_path / "base"
    folder.mkdir()
    monkeypatch.setenv("OUTPUT_DIR", str(folder))
    monkeypatch.setenv("HOST_OUTPUT_DIR", "/home/me/Karaoke")
    return folder


@pytest.fixture
def client(base):
    app = FastAPI()
    app.include_router(library_api.router)
    app.add_exception_handler(settings.StorageUnavailable, library_api.storage_unavailable)
    return TestClient(app)


def publish(sources, title="My Song", job_id="j1"):
    return library.publish(job_id, title, str(sources / "music.wav"), str(sources / "vocals.wav"))


def probe(path):
    return json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,duration_ts", "-of", "json", str(path)],
        check=True, capture_output=True).stdout)["streams"][0]


# ── Save folder ───────────────────────────────────────────────────────────────

def test_folder_can_be_changed_and_is_remembered(client, base):
    data = client.get("/settings").json()
    assert data["folder_path"] == "/home/me/Karaoke"

    data = client.put("/settings", json={"folder": "Party/2026"}).json()
    assert data["folder"] == "Party/2026"
    assert data["folder_path"] == "/home/me/Karaoke/Party/2026"
    assert data["folders"] == ["Party"]
    assert (base / "Party/2026").is_dir()
    assert settings.load()["folder"] == "Party/2026"  # read back from disk


def test_folder_accepts_the_path_the_user_sees(client):
    assert client.put("/settings", json={"folder": "/home/me/Karaoke/Kids/"}).json()["folder"] == "Kids"
    assert client.put("/settings", json={"folder": "/home/me/Karaoke"}).json()["folder"] == ""


@pytest.mark.parametrize("folder", [
    "../evil", "a/../../evil", "/etc", "/home/me/Karaoke-evil", ".hidden", "a\nb", "a\\b", "x" * 201,
])
def test_folder_rejects_bad_input(client, base, folder):
    assert client.put("/settings", json={"folder": folder}).status_code == 400
    assert settings.load()["folder"] == ""


def test_folder_rejects_symlinks_leaving_the_base(client, base, tmp_path):
    (tmp_path / "outside").mkdir()
    (base / "link").symlink_to(tmp_path / "outside")
    assert client.put("/settings", json={"folder": "link/new"}).status_code == 400
    assert not (tmp_path / "outside/new").exists()


def test_damaged_settings_fall_back_to_defaults(base):
    path = base / settings.SETTINGS_FILE
    for content in ("{broken", "[]", '{"folder": "../.."}', '{"folder": 5}'):
        path.write_text(content)
        assert settings.load() == {"folder": ""}


def test_missing_base_folder_is_reported(client, monkeypatch):
    monkeypatch.setenv("OUTPUT_DIR", "/nonexistent-karaoke")
    assert client.get("/settings").status_code == 503
    assert client.get("/library").status_code == 503


def test_songs_are_not_offered_as_save_folders(client, base, sources):
    (base / "Party").mkdir()
    publish(sources)
    assert client.get("/settings").json()["folders"] == ["Party"]


# ── Saving ────────────────────────────────────────────────────────────────────

def test_a_song_is_two_mp3_files(base, sources):
    assert publish(sources) == "My Song"
    assert os.listdir(base) == ["My Song"]
    assert sorted(os.listdir(base / "My Song")) == ["music.mp3", "vocals.mp3"]
    music, vocals = probe(base / "My Song/music.mp3"), probe(base / "My Song/vocals.mp3")
    assert music["codec_name"] == "mp3"
    assert music == vocals  # exactly the same length, so they stay together


def test_same_title_does_not_overwrite(base, sources):
    assert [publish(sources, job_id=str(i)) for i in range(3)] == ["My Song", "My Song (2)", "My Song (3)"]


def test_failed_publish_leaves_nothing_behind(base, sources):
    with pytest.raises(RuntimeError):
        library.publish("j", "Song", str(sources / "music.wav"), "/missing.wav")
    assert os.listdir(base) == []


@pytest.mark.parametrize("title,expected", [
    ('A/B: "C"?', "AB C"),
    ("  ..hidden.. ", "hidden"),
    ("???", "Karaoke"),
])
def test_safe_name(title, expected):
    assert library.safe_name(title) == expected


def test_safe_name_limits_bytes_not_characters():
    name = library.safe_name("গ" * 200)
    assert len(name.encode()) <= 150
    assert set(name) == {"গ"}


# ── Listing and playing ───────────────────────────────────────────────────────

def test_lists_only_complete_songs(client, base, sources, tmp_path):
    publish(sources, "আমার গান")
    (base / "Half").mkdir()
    (base / "Half/music.mp3").write_bytes(b"x")
    (base / "loose.mp3").write_bytes(b"x")
    outside = tmp_path / "outside"
    outside.mkdir()
    for track in library.TRACKS.values():
        (outside / track).write_bytes(b"x")
    (base / "Linked").symlink_to(outside)
    assert [song["name"] for song in client.get("/library").json()["songs"]] == ["আমার গান"]


def test_deleted_folder_gives_an_empty_library(client, base):
    client.put("/settings", json={"folder": "Gone"})
    (base / "Gone").rmdir()
    assert client.get("/library").json()["songs"] == []
    assert client.get("/settings").json()["writable"] is True


def test_tracks(client, base, sources):
    publish(sources)
    get = lambda name, track: client.get("/library/track", params={"name": name, "track": track})
    assert get("My Song", "music").content == (base / "My Song/music.mp3").read_bytes()
    assert get("My Song", "vocals").headers["content-type"] == "audio/mpeg"
    for name, track in (("My Song", "../x"), ("My Song", ""), ("../base/My Song", "music"), ("", "music")):
        assert get(name, track).status_code == 404


# ── Lyrics ────────────────────────────────────────────────────────────────────

def test_lyrics_are_looked_up_once_and_kept(client, base, sources):
    publish(sources, "Artist - Song")
    get = lambda: client.get("/library/lyrics", params={"name": "Artist - Song"}).json()
    found = MagicMock(status_code=200, json=lambda: {"lyrics": "আমার গান\nline two"})
    with patch("modules.lyrics.requests.post", return_value=found) as post:
        assert get() == get() == {"lyrics": "আমার গান\nline two"}
    post.assert_called_once()
    assert post.call_args[1]["json"]["title"] == "Artist - Song"
    assert (base / "Artist - Song/lyrics.txt").exists()


def test_missing_lyrics_are_not_an_error(client, base, sources):
    publish(sources)
    from requests import ConnectionError
    for result in ({"return_value": MagicMock(status_code=404)}, {"side_effect": ConnectionError()}):
        with patch("modules.lyrics.requests.post", **result):
            response = client.get("/library/lyrics", params={"name": "My Song"})
        assert response.status_code == 200 and response.json() == {"lyrics": ""}
    assert not (base / "My Song/lyrics.txt").exists()
    assert client.get("/library/lyrics", params={"name": "../x"}).status_code == 404
