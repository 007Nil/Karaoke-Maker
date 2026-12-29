"""User settings, stored in the base output folder so they survive restarts.

The base folder (OUTPUT_DIR) is fixed when the service starts. The user chooses
the save folder, which is always the base folder or something beneath it.
"""
import json
import logging
import os
import tempfile
import threading

logger = logging.getLogger(__name__)

SETTINGS_FILE = ".karaoke-settings.json"
# Folders holding one of these are songs, not places to save to
SONG_MARKERS = ("music.mp3", "music.flac")

_lock = threading.Lock()


class SettingsError(Exception):
    """The requested folder is not acceptable."""


class StorageUnavailable(Exception):
    """The output folder is missing, not configured or not writable."""


def base_dir() -> str:
    configured = os.environ.get("OUTPUT_DIR")
    if not configured:
        raise StorageUnavailable("OUTPUT_DIR is not configured")
    base = os.path.realpath(configured)
    if not os.path.isdir(base):
        raise StorageUnavailable("The base output folder does not exist")
    return base


def host_path(path: str) -> str:
    """Translate a path inside this service into the path the user sees."""
    base = base_dir()
    host_base = os.environ.get("HOST_OUTPUT_DIR") or base
    relative = os.path.relpath(path, base)
    return host_base if relative == "." else os.path.join(host_base, relative)


def normalise_folder(folder: str) -> str:
    """Validate user input and return a clean path relative to the base folder."""
    folder = folder.strip()
    if folder.startswith("/"):
        host_base = host_path(base_dir()).rstrip("/")
        if folder.rstrip("/") != host_base and not folder.startswith(host_base + "/"):
            raise SettingsError(f"The folder must be inside {host_base}")
        folder = folder[len(host_base):]

    parts = [part.strip() for part in folder.split("/") if part.strip()]
    for part in parts:
        if part.startswith("."):
            raise SettingsError("Folder names cannot start with a dot")
        if "\\" in part or any(ord(char) < 32 or ord(char) == 127 for char in part):
            raise SettingsError("The folder name contains invalid characters")
        if len(part.encode("utf-8")) > 200:
            raise SettingsError("The folder name is too long")
    return "/".join(parts)


def resolve_folder(folder: str) -> str:
    """Absolute path for a relative folder, refusing anything outside the base."""
    base = base_dir()
    target = os.path.realpath(os.path.join(base, normalise_folder(folder)))
    if os.path.commonpath([base, target]) != base:
        raise SettingsError("The folder must be inside the base folder")
    return target


def match_owner(path: str) -> None:
    """Give a new path to the base folder's owner; the container runs as root."""
    try:
        owner = os.stat(base_dir())
        os.chown(path, owner.st_uid, owner.st_gid)
    except (OSError, StorageUnavailable) as exc:
        logger.debug("Could not change owner of %s: %s", path, exc)


def ensure_folder(target: str) -> None:
    """Create a folder below the base and check that it can be written to."""
    base = base_dir()
    try:
        current = base
        for part in os.path.relpath(target, base).split(os.sep):
            current = os.path.normpath(os.path.join(current, part))
            if not os.path.isdir(current):
                os.mkdir(current)
                match_owner(current)
        with tempfile.TemporaryFile(dir=target):
            pass
    except OSError as exc:
        raise StorageUnavailable(
            f"Cannot write to {host_path(target)}: {exc.strerror or exc}"
        ) from exc


def load() -> dict:
    """Read the settings, replacing anything missing or invalid with defaults."""
    raw = {}
    try:
        with open(os.path.join(base_dir(), SETTINGS_FILE), encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        logger.warning("Ignoring unreadable settings file: %s", exc)
    if not isinstance(raw, dict):
        raw = {}

    folder = raw.get("folder")
    try:
        folder = normalise_folder(folder) if isinstance(folder, str) else ""
        resolve_folder(folder)
    except SettingsError:
        logger.warning("Ignoring invalid saved folder: %r", folder)
        folder = ""
    return {"folder": folder}


def current_folder() -> str:
    return resolve_folder(load()["folder"])


def choose_folder(folder: str) -> None:
    relative = normalise_folder(folder)
    ensure_folder(resolve_folder(relative))
    path = os.path.join(base_dir(), SETTINGS_FILE)
    temporary = f"{path}.tmp"
    with _lock:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump({"folder": relative}, handle, ensure_ascii=False)
        match_owner(temporary)
        os.replace(temporary, path)


def describe() -> dict:
    base = base_dir()
    data = load()
    target = resolve_folder(data["folder"])
    folders = sorted(
        entry.name
        for entry in os.scandir(base)
        if entry.is_dir(follow_symlinks=False)
        and not entry.name.startswith(".")
        and not any(os.path.isfile(os.path.join(entry.path, name)) for name in SONG_MARKERS)
    )
    probe = target
    while not os.path.isdir(probe):
        probe = os.path.dirname(probe)
    return {
        "folder": data["folder"],
        "base_path": host_path(base),
        "folder_path": host_path(target),
        "folders": folders,
        "writable": os.access(probe, os.W_OK | os.X_OK),
    }
