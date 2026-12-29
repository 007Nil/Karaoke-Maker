"""HTTP endpoints for the settings and the song library (no ML imports)."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

import modules.library as library
import modules.settings as settings

router = APIRouter()


class FolderRequest(BaseModel):
    folder: str


def storage_unavailable(_request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@router.get("/settings")
def get_settings():
    return settings.describe()


@router.put("/settings")
def put_settings(req: FolderRequest):
    try:
        settings.choose_folder(req.folder)
    except (settings.SettingsError, settings.StorageUnavailable) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return settings.describe()


@router.get("/library")
def get_library():
    return {
        "folder_path": settings.host_path(settings.current_folder()),
        "songs": library.list_songs(),
    }


@router.get("/library/track")
def get_track(name: str, track: str):
    try:
        return FileResponse(library.track_path(name, track), media_type="audio/mpeg")
    except library.SongNotFound as exc:
        raise HTTPException(status_code=404, detail="Song not found") from exc


@router.get("/library/lyrics")
def get_lyrics(name: str):
    try:
        return {"lyrics": library.get_lyrics(name)}
    except library.SongNotFound as exc:
        raise HTTPException(status_code=404, detail="Song not found") from exc
