# Karaoke Maker

Paste a YouTube link, then sing along in your browser with your own music and singer volume. Everything runs on your own computer.

## Features

- **Paste a link** to a YouTube video or a YouTube Music song
- **Karaoke**: the song is split with AI into two MP3 files, one with the music and one with the singer
- **Player**: change the music and singer volume while the song plays. The singer starts at 0%, and your browser remembers the last levels.
- **Lyrics**: shown as text below the player when they are found, with a link to search Google
- **Library**: all songs in your folder, and you choose which folder to use
- **MP3**: download the original audio, or save it on the server

Separation is done by [Demucs](https://github.com/facebookresearch/demucs) (Meta's open-source model, PyTorch-based).

---

## Running with Docker (recommended)

Requires [Docker](https://docs.docker.com/get-docker/) with [Docker Compose](https://docs.docker.com/compose/). The images need roughly 15 GB of disk space.

1. Create the folder where your songs will be kept:

   ```bash
   mkdir -p ~/Karaoke
   ```

2. Copy the example settings and set `KARAOKE_BASE_DIR` to the full path of that folder (do not use `~`):

   ```bash
   cp .env.example .env
   ```

3. Start the app and open http://localhost:3000:

   ```bash
   docker compose up --build
   ```

To stop it: `docker compose down`. Your songs stay in your folder.

> The **first karaoke request** downloads the Demucs model (about 80 MB). It is kept in a Docker volume.

In the app you can choose or create any folder inside `KARAOKE_BASE_DIR`. To use a location outside it, change `.env` and run `docker compose up -d`.

### How long does it take?

Splitting runs on the CPU and takes nearly twice the length of the song on an older laptop CPU. You only wait once per song: playing and changing the volume are instant.

### Your files

```
<KARAOKE_BASE_DIR>/
  .karaoke-settings.json      the chosen folder
  MP3/                        plain MP3s saved with "Save to server"
  <chosen folder>/
    Song/
      music.mp3
      vocals.mp3
      lyrics.txt              only if lyrics were found
```

Each song is a normal folder, so you can rename, copy or delete it yourself.

### If YouTube refuses the download

YouTube sometimes answers "Sign in to confirm you're not a bot". Try these in order:

1. Wait a few minutes and try again. The block is often temporary.
2. As a last resort, let the app use the cookies of a signed-in YouTube account.

> **Warning:** a cookies file gives anyone who has it access to that Google account. yt-dlp also warns that using an account this way can get it banned, temporarily or permanently. Use a secondary account, not your main one.

To set up cookies:

1. Install a browser extension that exports `cookies.txt` files. yt-dlp suggests [Get cookies.txt LOCALLY](https://chrome.google.com/webstore/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc) for Chrome and [cookies.txt](https://addons.mozilla.org/en-US/firefox/addon/cookies-txt/) for Firefox. Avoid the Chrome extension "Get cookies.txt" without "LOCALLY": it was reported as malware. Allow the extension in private windows.
2. Open a new private window and sign in to YouTube with the secondary account.
3. In the same tab, open `https://www.youtube.com/robots.txt`. Keep no other private tab open.
4. Export the `youtube.com` cookies, then close the private window and do not open that session again. Otherwise YouTube replaces the cookies and the file stops working.
5. Move the file outside this project and outside `KARAOKE_BASE_DIR`, and make it private:

   ```bash
   mkdir -p ~/.config/karaoke-maker
   mv ~/Downloads/<exported file>.txt ~/.config/karaoke-maker/youtube-cookies.txt
   chmod 600 ~/.config/karaoke-maker/youtube-cookies.txt
   ```

6. Add the full path to `.env` (do not use `~`), then run `docker compose up -d`:

   ```
   YOUTUBE_COOKIES_FILE=/home/you/.config/karaoke-maker/youtube-cookies.txt
   ```

When you replace the file later, run `docker compose restart mp3-download karaoke-driver`. To stop using cookies, remove the line from `.env`, run `docker compose up -d`, and delete the file.

The steps follow the yt-dlp wiki: [exporting YouTube cookies](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies) and [cookies FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp).

### Lyrics

Lyrics are looked up online by the song's folder name, first on [lrclib.net](https://lrclib.net), then lyrics.ovh, then lyricsbangla.com (offline at the moment). They are plain text and do not scroll with the music. A lookup normally takes a few seconds.

Only lyrics whose title really matches are shown, and the artist must match too if the name has one. A name like `Artist - Song` works best. With only a title, nothing is shown when several different songs share it. You can rename the song's folder and open the song again.

If nothing is found, use the Google link and paste the lyrics into `lyrics.txt` in the song's folder.

> **Privacy:** the song's name is sent to these websites when you open a song without saved lyrics.

---

## Running manually (development)

Prerequisites: Node.js 20+, Python 3.11, `ffmpeg`, and [`deno`](https://deno.com/) (yt-dlp needs it for YouTube).

Run each service in its own terminal, starting from the repository root. The `[default]` in the yt-dlp command matters: it installs the scripts that solve YouTube's JavaScript challenges. To use a cookies file, set `YOUTUBE_COOKIES_FILE` for the first two services.

```bash
# MP3 download
cd karaoke_utils/download_mp3
pip install -r requirements.txt
pip install "yt-dlp[default] @ https://github.com/yt-dlp/yt-dlp/archive/refs/heads/master.tar.gz"
OUTPUT_DIR=~/Karaoke/MP3 uvicorn main:app --reload --port 8002
```

```bash
# Karaoke driver (the OUTPUT_DIR folder must exist)
cd karaoke_utils/karaoke_driver
pip install -r requirements.txt
pip install "yt-dlp[default] @ https://github.com/yt-dlp/yt-dlp/archive/refs/heads/master.tar.gz"
OUTPUT_DIR=~/Karaoke uvicorn main:app --reload --port 8003
```

```bash
# Lyrics (optional)
cd karaoke_utils/lyrics_service
pip install -r requirements.txt
uvicorn main:app --reload --port 8004
```

```bash
# Frontend
cd karaoke_web
npm install
npm run dev
```

## Running tests

```bash
pytest tests/ -v    # in each Python service directory (needs pytest and "httpx<0.28")
npm test            # in karaoke_web/
```

---

## Architecture

```
Browser (React, Tailwind CSS, shadcn/ui)
  → Next.js App Router (port 3000), /api/* routes as a proxy layer
        → mp3-download    (port 8002)  yt-dlp
        → karaoke-driver  (port 8003)  yt-dlp, Demucs, ffmpeg, song library
              → lyrics-service  (port 8004)  lrclib.net, lyrics.ovh, lyricsbangla.com
```

The Python ports are only reachable from your own computer. The web app has no login, so anyone on your network who can reach port 3000 can use it.

### Karaoke pipeline

1. Download only the audio with yt-dlp
2. Split it into music and singer with Demucs (`htdemucs`)
3. Save both as MP3 files in the song's folder

The browser plays both files together and sets their volumes. Nothing is mixed on the server.
