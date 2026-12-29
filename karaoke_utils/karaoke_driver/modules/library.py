"""The song library. There is no database: a song is a folder with two MP3 files.

<chosen folder>/<song name>/music.mp3, vocals.mp3, and lyrics.txt once found.
Volume levels are never stored here; the player mixes both tracks live.
"""
import logging
import os
import re
import shutil
import subprocess
import threading

import modules.lyrics as lyrics
import modules.settings as settings

logger = logging.getLogger(__name__)

TRACKS = {"music": "music.mp3", "vocals": "vocals.mp3"}
LYRICS_FILE = "lyrics.txt"

_publish_lock = threading.Lock()


class SongNotFound(Exception):
    pass


def _is_song(entry: os.DirEntry) -> bool:
    if entry.name.startswith(".") or not entry.is_dir(follow_symlinks=False):
        return False
    tracks = (os.path.join(entry.path, name) for name in TRACKS.values())
    return all(os.path.isfile(path) and not os.path.islink(path) for path in tracks)


def _scan() -> list[os.DirEntry]:
    try:
        return [entry for entry in os.scandir(settings.current_folder()) if _is_song(entry)]
    except FileNotFoundError:
        return []


def list_songs() -> list[dict]:
    """All songs in the chosen folder, newest first."""
    songs = []
    for entry in _scan():
        try:
            saved_at = os.stat(os.path.join(entry.path, TRACKS["music"])).st_mtime_ns // 1_000_000
        except FileNotFoundError:  # removed while we were looking
            continue
        songs.append({"name": entry.name, "saved_at": saved_at})
    return sorted(songs, key=lambda song: song["saved_at"], reverse=True)


def _find(name: str) -> str:
    """Folder of a song. The name is only ever compared, never used as a path."""
    for entry in _scan():
        if entry.name == name:
            return entry.path
    raise SongNotFound(name)


def track_path(name: str, track: str) -> str:
    if track not in TRACKS:
        raise SongNotFound(name)
    return os.path.join(_find(name), TRACKS[track])


def get_lyrics(name: str) -> str:
    """Saved lyrics, or a fresh lookup that is saved when it finds something."""
    path = os.path.join(_find(name), LYRICS_FILE)
    if os.path.isfile(path) and not os.path.islink(path):
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    text = lyrics.look_up(name)
    if text:
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            settings.match_owner(path)
        except OSError as exc:
            logger.warning("Could not save lyrics: %s", exc)
    return text


def safe_name(title: str) -> str:
    """A folder name that is valid everywhere, limited in bytes for non-Latin titles."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "", title)
    name = name.encode("utf-8", "ignore")[:150].decode("utf-8", "ignore").strip(" .")
    return name or "Karaoke"


def _encode_mp3(wav_path: str, mp3_path: str) -> None:
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", wav_path,
         "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", mp3_path],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Saving the MP3 failed: {result.stderr[-300:]}")


def publish(job_id: str, title: str, music_wav: str, vocals_wav: str) -> str:
    """Save both tracks as a new song and return its name.

    The song is built in a hidden folder and renamed when complete, so a
    half-saved song never shows up in the library.
    """
    folder = settings.current_folder()
    settings.ensure_folder(folder)
    staging = os.path.join(folder, f".tmp-{job_id}")
    os.mkdir(staging)
    try:
        for track, wav in (("music", music_wav), ("vocals", vocals_wav)):
            path = os.path.join(staging, TRACKS[track])
            _encode_mp3(wav, path)
            settings.match_owner(path)
        settings.match_owner(staging)

        with _publish_lock:
            wanted = name = safe_name(title)
            number = 2
            while os.path.lexists(os.path.join(folder, name)):
                name, number = f"{wanted} ({number})", number + 1
            os.rename(staging, os.path.join(folder, name))
        return name
    finally:
        shutil.rmtree(staging, ignore_errors=True)
