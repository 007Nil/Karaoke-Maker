# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Karaoke Maker turns a pasted YouTube link into a plain MP3 or a karaoke song: two MP3 files (music and singer) that the browser plays together with a live volume slider for each, and the lyrics as text. There is no video, no server-side mixing and no search. Keep it simple; the user dislikes over-engineering. It is a monorepo with:

- `karaoke_web/` — Next.js 14 App Router frontend (TypeScript, Tailwind CSS, shadcn/ui)
- `karaoke_utils/` — Three isolated FastAPI Python microservices (`download_mp3`, `karaoke_driver`, `lyrics_service`)

## Commands

### Web App (run from `karaoke_web/`)

```bash
npm run dev        # Start Next.js dev server on port 3000
npm run build      # Production build
npm run lint       # Run ESLint
npm run test       # Run Jest tests (config: jest.config.mjs)
npx tsc --noEmit   # Type check

npx jest src/__tests__/api/library.test.ts  # Single test file
npx jest -t "part of test name"             # Single test by name
```

### Python Services (each run from its own directory)

```bash
OUTPUT_DIR=~/Karaoke/MP3 uvicorn main:app --reload --port 8002   # download_mp3
OUTPUT_DIR=~/Karaoke uvicorn main:app --reload --port 8003       # karaoke_driver
uvicorn main:app --reload --port 8004                            # lyrics_service

pytest tests/ -v                          # needs pytest and "httpx<0.28"
pytest tests/test_library.py -k lyrics    # Single test (karaoke_driver)
```

- `download_mp3` and `karaoke_driver` need `ffmpeg`, `deno` (yt-dlp runs with `--js-runtimes deno`), and yt-dlp from GitHub master (PyPI lags YouTube changes): `pip install "yt-dlp[default] @ https://github.com/yt-dlp/yt-dlp/archive/refs/heads/master.tar.gz"`. The `[default]` extra installs `yt-dlp-ejs`, the challenge solver scripts; without it, formats go missing and we saw intermittent HTTP 403 and bot-check failures.
- `karaoke_driver/main.py` imports `torch` at module load, so `test_pipeline.py` needs the full requirements. `test_library.py` needs only ffmpeg and FastAPI. `benchmarks/README.md` has CPU-only wheel instructions.
- Changing `requirements.txt` or an earlier line in `karaoke_driver/Dockerfile` makes the next build download about 10 GB again.

### Docker (run from repo root)

```bash
cp .env.example .env         # once; set KARAOKE_BASE_DIR to an existing folder (absolute path)
docker compose up --build    # Build and start all 4 services
docker compose down          # Stop all services
```

Compose refuses to start without `KARAOKE_BASE_DIR`. The Python ports are bound to `127.0.0.1`; only the web port 3000 is reachable from the network. The app has no authentication.

## Architecture

**Next.js API-route BFF pattern**: the browser only calls `/api/*`, which proxies to the Python services.

```
Browser → Next.js /api/* → mp3-download    (port 8002)
                         → karaoke-driver  (port 8003) → lyrics-service (port 8004)
```

### Data Flow

1. **Link**: `UrlInput` → `GET /api/video?url=` → `lib/youtube.ts` validates and cleans the link, then YouTube oEmbed gives title and thumbnail. If oEmbed is unreachable, fallback details are used so a job can still start.
2. **MP3**: `POST /api/download-mp3 {video_url, video_title}` → `{job_id}` → poll `GET /api/mp3-status/{id}` every 3s → `GET /api/download?job_id=`, or `POST /api/save-to-server {job_id, sub_path}` to save under `<base>/MP3`
3. **Karaoke**: `POST /api/karaoke {video_url}` → `{job_id}` → poll `GET /api/job/{id}` every 3s → at `done`, `library_name` names the saved song and "Play now" opens `/library?song=<name>`
4. **Library**: `GET /api/library`, `GET /api/library/audio?name=&track=` (`music` or `vocals`; not called "track" because ad blockers block `/track?name=`), `GET /api/library/lyrics?name=` → `{lyrics}` (empty when not found), `GET`/`PUT /api/settings {folder}`

`KaraokeStatusModal` handles both job kinds (`mode="karaoke" | "mp3"`), so both status endpoints must return `status`, `progress_message` and `error`. `lib/karaokeService.ts` holds the shared proxy helpers.

### Karaoke Pipeline (`karaoke_driver/main.py`, `_run_pipeline`)

Status states: `queued → downloading → extracting → separating → encoding → done | error`. Stages communicate through fixed filenames in a per-job temp directory, removed at the end.

1. Download only the audio (`raw.*`) and get the title in one yt-dlp run (each run is a new YouTube session, and more sessions make a bot check more likely)
2. Extract `original.mp3` with ffmpeg
3. Separate with the demucs CLI (`htdemucs`, 2 stems, `modules/vocal_remover.py`). `--clip-mode clamp` keeps the balance between the stems.
4. `library.publish()` encodes both tracks to MP3 with the same settings, so they have the same length. The song is built in a hidden `.tmp-<job_id>` folder, then renamed into place.

### yt-dlp and YouTube Cookies

Every yt-dlp call goes through `ytdlp.run()`. The services are built separately, so `download_mp3/ytdlp.py` and `karaoke_driver/modules/ytdlp.py` are identical copies; a test checks this.

- YouTube's bot check is intermittent. It gets a short message for the user; the full stderr is in the service log.
- Cookies are opt-in: `YOUTUBE_COOKIES_FILE` in `.env` is mounted read-only (`/dev/null` when unset). yt-dlp writes to its cookies file, so each run gets a private copy in `/dev/shm`, deleted afterwards. Only valid entries are copied, because yt-dlp prints malformed ones to stderr. Never log cookies, never disable certificate checks, and never put the file in the library folder.

### Library and Player

- `modules/library.py`: there is no database. A song is a folder with `music.mp3` and `vocals.mp3`. Names from requests are only compared with the folder listing, never used as paths; keep it that way.
- `modules/lyrics.py` asks `lyrics_service` by song name when a song is opened. Found lyrics are kept in `lyrics.txt`; a failed lookup is not saved and is tried again next time.
- `modules/settings.py`: the chosen folder, which must stay inside `OUTPUT_DIR`.
- `library_api.py`: the endpoints, without ML imports so they can be tested alone.
- New files are given to the owner of the base folder, because the container runs as root.
- Web: `lib/stemPlayer.ts` decodes both tracks and plays them on one Web Audio clock, so they cannot drift apart. `lib/levels.ts` keeps the volume levels in the browser's localStorage (first use: music 100, singer 0). Levels are never saved with a song.

```
<KARAOKE_BASE_DIR>/
  .karaoke-settings.json                 {"folder"}
  MP3/                                   plain MP3s saved by download_mp3
  <chosen folder>/
    Song/  music.mp3  vocals.mp3  lyrics.txt (if found)
```

### Environment Variables

Set in `docker-compose.yml`, or `karaoke_web/.env.local` for the web app in local dev. Service URLs default to `localhost`.

- Compose (`.env`): `KARAOKE_BASE_DIR` (required), `YOUTUBE_COOKIES_FILE` (optional), `GENIUS_API_TOKEN` (passed to `lyrics_service`, which does not read it yet)
- Web: `MP3_DOWNLOAD_URL`, `KARAOKE_URL`, `KARAOKE_ENABLED` (`"false"` hides the Karaoke button)
- `download_mp3`, `karaoke_driver`: `OUTPUT_DIR` (required to save; for `karaoke_driver` it must exist), `HOST_OUTPUT_DIR` (the same folder as the user sees it; only used in displayed paths), `YOUTUBE_COOKIES_FILE` (optional)
- `karaoke_driver`: `LYRICS_SERVICE_URL`

### Job State

Jobs live in process memory only (`karaoke_driver/job_store.py` singleton `store`; a `_jobs` dict in `download_mp3/main.py`). They are lost on restart, including `--reload`, and the services cannot run with multiple workers. Change karaoke jobs through `store.update()`, `store.set_done()` and `store.set_error()`. Finished songs are on disk and are not affected.

### Lyrics Service

`get_lyrics()` in `lyrics_service/main.py` tries lrclib.net, then lyrics.ovh, then the lyricsbangla.com scraper. The song title and artist are sent to these sites, and nothing else; the User-Agent is generic on purpose. Plain text only, no timed lyrics.

- `matching.py` cleans names (`(Official Video)`, ` (2)`, `- Cover`) and compares them strictly: no lyrics are better than wrong lyrics. A title without artist is refused when the results are different songs.
- lyrics.ovh needs an artist and returns only text, so its answers cannot be checked.
- A failing source never stops the next one. Timeouts are short and nothing is retried: all sources together must stay well below the 30s that `karaoke_driver` waits (a test checks this).
- Scraper results are cached for 24h in `~/.karaoke/cache/lyrics`. `LYRICS_IMPLEMENTATION.md` is partly outdated (it lists files that don't exist).

### Known Gaps (delete entries as they are fixed)

- `lyricsbangla.com` is offline (TLS error, checked 2026-12-29), so its scraper is only tested with mocked pages. lrclib.net has some Bengali songs, but many are missing.
- `english_scraper.py` (lyrics.com) is not used.
- The player decodes both tracks fully in memory: about 40 MB per minute of song.
- Temp files stay in `/tmp` when a service stops during a job, and after every MP3 job.
- Left over from the old video and streaming design: the fonts and `moviepy` in the `karaoke_driver` image (removing them triggers the 10 GB rebuild) and `benchmarks/`.
