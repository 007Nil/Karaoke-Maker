import logging
import shutil
import tempfile
import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

import modules.youtube as ytube
import modules.library as library
import modules.settings as settings
import modules.vocal_remover as vr
from job_store import JobStatus, store
from library_api import router as library_router, storage_unavailable

logger = logging.getLogger(__name__)

app = FastAPI(title="Karaoke Driver Service")
app.include_router(library_router)
app.add_exception_handler(settings.StorageUnavailable, storage_unavailable)


class KaraokeRequest(BaseModel):
    video_url: str


def _run_pipeline(job_id: str, video_url: str, tmp_dir: str) -> None:
    try:
        store.update(job_id, status=JobStatus.DOWNLOADING, progress_message="Downloading audio…")
        title = ytube.download_audio(video_url, tmp_dir)
        store.update(job_id, video_title=title)

        store.update(job_id, status=JobStatus.EXTRACTING, progress_message="Extracting audio…")
        ytube.extract_audio(tmp_dir)

        store.update(job_id, status=JobStatus.SEPARATING,
                     progress_message="Separating music and singer (this takes a while)…")
        music_wav, vocals_wav = vr.separate(tmp_dir)

        store.update(job_id, status=JobStatus.ENCODING, progress_message="Saving to your library…")
        name = library.publish(job_id, title, music_wav, vocals_wav)
        store.set_done(job_id, library_name=name)
        logger.info("Job %s saved as %s", job_id, name)

    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        store.set_error(job_id, str(exc))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.post("/karaoke")
def create_karaoke(req: KaraokeRequest, background_tasks: BackgroundTasks):
    if not ytube.is_youtube_link(req.video_url):
        raise HTTPException(status_code=400, detail="Not a YouTube link")
    # Fail now rather than after a long separation
    settings.ensure_folder(settings.current_folder())

    job_id = uuid.uuid4().hex
    store.create(job_id)
    tmp_dir = tempfile.mkdtemp(prefix="karaoke_")
    background_tasks.add_task(_run_pipeline, job_id, req.video_url, tmp_dir)
    return {"job_id": job_id}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    job = store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/health")
def health():
    return {"status": "ok"}
