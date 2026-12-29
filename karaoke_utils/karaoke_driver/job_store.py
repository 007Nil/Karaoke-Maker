import threading
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class JobStatus(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    EXTRACTING = "extracting"
    SEPARATING = "separating"
    ENCODING = "encoding"
    DONE = "done"
    ERROR = "error"


@dataclass
class Job:
    job_id: str
    status: JobStatus = JobStatus.QUEUED
    progress_message: str = "Job queued"
    error: Optional[str] = None
    video_title: Optional[str] = None
    library_name: Optional[str] = None  # Name of the saved song, once finished


class JobStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}

    def create(self, job_id: str) -> Job:
        job = Job(job_id=job_id)
        with self._lock:
            self._jobs[job_id] = job
        return job

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self, job_id: str, **kwargs) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                for key, value in kwargs.items():
                    setattr(job, key, value)

    def set_done(self, job_id: str, library_name: str) -> None:
        self.update(
            job_id,
            status=JobStatus.DONE,
            progress_message="Karaoke ready",
            library_name=library_name,
        )

    def set_error(self, job_id: str, error: str) -> None:
        self.update(
            job_id,
            status=JobStatus.ERROR,
            progress_message="Processing failed",
            error=error,
        )


store = JobStore()
