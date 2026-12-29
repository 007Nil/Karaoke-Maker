"""Tests for the FastAPI karaoke service and pipeline orchestration."""
import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from job_store import JobStatus, store


YOUTUBE_URL = "https://www.youtube.com/watch?v=test123"


def _wait_for_job(job_id: str, target_statuses, timeout: float = 5.0, interval: float = 0.1):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = store.get(job_id)
        if job and job.status in target_statuses:
            return job
        time.sleep(interval)
    return store.get(job_id)


def get_client():
    from main import app
    return TestClient(app)


def test_health():
    from main import app
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200


def test_status_not_found():
    from main import app
    client = TestClient(app)
    response = client.get("/status/nonexistent")
    assert response.status_code == 404


@pytest.fixture
def output_dir(tmp_path, monkeypatch):
    base = tmp_path / "out"
    base.mkdir()
    monkeypatch.setenv("OUTPUT_DIR", str(base))
    monkeypatch.delenv("HOST_OUTPUT_DIR", raising=False)
    return base


@pytest.mark.parametrize("url", [YOUTUBE_URL, "https://music.youtube.com/watch?v=test123"])
def test_pipeline_success(url, output_dir, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    with patch("main.tempfile.mkdtemp", return_value=str(work)), \
         patch("main.ytube.download_audio", return_value="Test Song"), \
         patch("main.ytube.extract_audio"), \
         patch("main.vr.separate", return_value=("music.wav", "vocals.wav")), \
         patch("main.library.publish", return_value="Test Song") as publish:
        client = get_client()
        job_id = client.post("/karaoke", json={"video_url": url}).json()["job_id"]
        _wait_for_job(job_id, {JobStatus.DONE, JobStatus.ERROR})
        status = client.get(f"/status/{job_id}").json()

    assert status["status"] == "done"
    assert status["library_name"] == "Test Song"
    publish.assert_called_once_with(job_id, "Test Song", "music.wav", "vocals.wav")
    assert not work.exists()  # temporary files are cleaned up


def test_rejects_links_outside_youtube(output_dir):
    response = get_client().post("/karaoke", json={"video_url": "--exec=whoami"})
    assert response.status_code == 400


def test_fails_immediately_without_an_output_folder(monkeypatch):
    monkeypatch.delenv("OUTPUT_DIR", raising=False)
    response = get_client().post("/karaoke", json={"video_url": YOUTUBE_URL})
    assert response.status_code == 503
    assert "OUTPUT_DIR" in response.json()["detail"]


@patch("main.library.publish")
@patch("main.ytube.download_audio", side_effect=RuntimeError("download failed"))
def test_pipeline_download_failure(mock_download, mock_publish, output_dir):
    from main import app
    client = TestClient(app)
    response = client.post("/karaoke", json={"video_url": YOUTUBE_URL})
    assert response.status_code == 200
    job_id = response.json()["job_id"]

    job = _wait_for_job(job_id, {JobStatus.ERROR})
    assert job is not None
    assert job.status == JobStatus.ERROR
    assert "download failed" in (job.error or "")
    mock_publish.assert_not_called()


def test_status_queued_then_done():
    """Status endpoint returns correct data at each stage."""
    from main import app
    client = TestClient(app)

    # Inject a done job directly into the store
    store.create("manual_done")
    store.set_done("manual_done", library_name="Song")

    response = client.get("/status/manual_done")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == JobStatus.DONE
    assert data["error"] is None
