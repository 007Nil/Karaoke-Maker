import logging
import os
import re
import shutil
import tempfile
import threading
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

import ytdlp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="MP3 Download Service")

_jobs: dict[str, dict] = {}
_lock = threading.Lock()


YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be",
}


def _is_youtube_link(link: str) -> bool:
    try:
        parts = urlsplit(link)
        return parts.scheme in ("http", "https") and parts.hostname in YOUTUBE_HOSTS
    except ValueError:
        return False


def _safe_filename(title: str) -> str:
    """Strip filesystem-unsafe characters, limited in bytes for non-Latin titles."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip()
    return name.encode("utf-8", "ignore")[:200].decode("utf-8", "ignore").strip()


class DownloadRequest(BaseModel):
    video_url: str
    video_title: str = ""


def _run_download(job_id: str, video_url: str, output_template: str) -> None:
    with _lock:
        _jobs[job_id]["status"] = "downloading"
        _jobs[job_id]["progress_message"] = "Downloading audio…"
    logger.info("Job %s: starting yt-dlp for %s", job_id, video_url)
    try:
        output = ytdlp.run(
            [
                "-f", "bestaudio/best",
                "-x",
                "--audio-format", "mp3",
                "--audio-quality", "0",
                "--embed-thumbnail",           # embed YouTube thumbnail as album art
                "--convert-thumbnails", "jpg", # convert WebP → JPEG before embedding
                "--embed-metadata",            # write ID3 tags (title, artist, album, etc.)
                "--parse-metadata", "%(uploader)s:%(artist)s",  # map channel name → Artist tag
                "--no-cache-dir",              # disable cache to avoid JS runtime issues
                "--no-continue",               # don't resume partial downloads
                "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
                "-o", output_template,
            ],
            video_url,
        )
        logger.info("Job %s: yt-dlp output:\n%s", job_id, output[-3000:])
        with _lock:
            _jobs[job_id]["status"] = "done"
            _jobs[job_id]["progress_message"] = "MP3 ready"
        logger.info("Job %s: MP3 download complete", job_id)
    except Exception as e:
        logger.exception("MP3 download failed for job %s", job_id)
        with _lock:
            _jobs[job_id]["status"] = "error"
            _jobs[job_id]["error"] = str(e)


@app.post("/download")
def download(req: DownloadRequest, background_tasks: BackgroundTasks):
    if not _is_youtube_link(req.video_url):
        raise HTTPException(status_code=400, detail="Not a YouTube link")
    job_id = uuid.uuid4().hex
    tmp_dir = tempfile.mkdtemp(prefix="mp3_")
    safe_title = _safe_filename(req.video_title) or job_id
    output_path = os.path.join(tmp_dir, f"{safe_title}.mp3")
    # yt-dlp reads "%" in the name as the start of a field, so it is doubled
    output_template = os.path.join(tmp_dir, safe_title.replace("%", "%%") + ".%(ext)s")
    with _lock:
        _jobs[job_id] = {
            "status": "queued",
            "path": output_path,
            "progress_message": "Job queued…",
            "error": None,
        }
    background_tasks.add_task(_run_download, job_id, req.video_url, output_template)
    return {"job_id": job_id}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    with _lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job_id,
        "status": job["status"],
        "progress_message": job["progress_message"],
        "error": job["error"],
    }


@app.get("/file/{job_id}")
def get_file(job_id: str):
    with _lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=job["error"])
    if job["status"] != "done" or not job["path"]:
        raise HTTPException(status_code=409, detail="File not ready")

    file_path = job["path"]
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=file_path,
        media_type="audio/mpeg",
        filename=Path(file_path).name,
    )


def _match_owner(root: str, dest: str) -> None:
    """Give new files to the owner of the output folder; the container runs as root."""
    try:
        owner = os.stat(os.path.dirname(root))
        path = dest
        while os.path.commonpath([root, path]) == root:
            if os.stat(path).st_uid == os.getuid():
                os.chown(path, owner.st_uid, owner.st_gid)
            path = os.path.dirname(path)
    except OSError as exc:
        logger.debug("Could not change owner of %s: %s", dest, exc)


class SaveRequest(BaseModel):
    sub_path: str


@app.post("/save/{job_id}")
def save_file(job_id: str, req: SaveRequest):
    output_dir = os.environ.get("OUTPUT_DIR")
    if not output_dir:
        raise HTTPException(status_code=400, detail="OUTPUT_DIR not configured on server")

    with _lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=job["error"])
    if job["status"] != "done" or not job["path"]:
        raise HTTPException(status_code=409, detail="File not ready yet")

    src = job["path"]
    if not os.path.isfile(src):
        raise HTTPException(status_code=404, detail="Source file missing on disk")

    # Prevent path traversal outside OUTPUT_DIR
    root = os.path.realpath(output_dir)
    dest_dir = os.path.realpath(os.path.join(root, req.sub_path))
    if os.path.commonpath([root, dest_dir]) != root:
        raise HTTPException(status_code=400, detail="Invalid path: must be within OUTPUT_DIR")

    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(src))
    shutil.copy2(src, dest)
    _match_owner(root, dest)
    logger.info("Job %s: saved to %s", job_id, dest)
    # Report the path on the user's machine, not the one inside the container
    host_root = os.environ.get("HOST_OUTPUT_DIR") or root
    return {"saved_to": os.path.join(host_root, os.path.relpath(dest, root))}


@app.get("/health")
def health():
    return {"status": "ok"}
