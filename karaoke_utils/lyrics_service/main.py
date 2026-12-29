"""
Lyrics Service for Karaoke Maker.
Looks lyrics up on lrclib.net, then lyrics.ovh, then lyricsbangla.com.
Supports English and Bengali lyrics.
"""

import logging
from typing import Optional, Dict, Any
from urllib.parse import quote

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langdetect import detect

from matching import matches, same_song, split_name
from scraper.scraping_manager import get_scraping_manager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Lyrics Service")


class TextRequest(BaseModel):
    text: str


class LyricsRequest(BaseModel):
    video_url: str
    title: str


class LyricsResponse(BaseModel):
    lyrics: str
    language: str
    source: str


class LanguageDetectionResponse(BaseModel):
    language: str
    confidence: float


LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"
LYRICS_OVH_BASE_URL = "https://api.lyrics.ovh"

# (connect, read) in seconds. karaoke_driver waits 30s for all sources together,
# so failed requests are not repeated.
LRCLIB_TIMEOUT = (2, 5)
LYRICS_OVH_TIMEOUT = (2, 4)


def detect_language(text: str) -> str:
    """
    Detect the language of the given text.
    Returns 'en' for English, 'bn' for Bengali, or 'unknown' if undetected.
    """
    if not text:
        return 'en'
    
    try:
        # Simple heuristic for Bengali detection based on Unicode range
        if any('\u0980' <= char <= '\u09FF' for char in text):
            return 'bn'
        # More sophisticated detection
        detected_lang = detect(text)
        return detected_lang if detected_lang in ['en', 'bn'] else 'unknown'
    except Exception:
        # If language detection fails, try heuristic detection
        if any('\u0980' <= char <= '\u09FF' for char in text):
            return 'bn'
        return 'en'  # Default to English


def parse_artist_title_from_query(query: str) -> tuple:
    """
    Parse artist and title from a query string.
    Handles formats like "Artist - Song Title" or just "Song Title".
    
    Args:
        query: Raw query string
        
    Returns:
        Tuple of (artist, title)
    """
    parts = split_name(query)
    if len(parts) > 1:
        return parts[0], parts[1]
    return "", parts[0] if parts else ""


def get_lyrics_from_lrclib(name: str) -> Optional[Dict[str, Any]]:
    """
    Search lrclib.net and return the plain lyrics of a result that really matches.

    API docs: https://lrclib.net/docs
    """
    parts = split_name(name)
    if not parts:
        return None
    params = {"q": " ".join(parts[:2])} if len(parts) > 1 else {"track_name": parts[0]}
    response = requests.get(
        LRCLIB_SEARCH_URL,
        params=params,
        headers={"User-Agent": "KaraokeMaker/1.0"},
        timeout=LRCLIB_TIMEOUT,
    )
    response.raise_for_status()

    found = [
        lyrics
        for song in response.json()
        if not song.get("instrumental")
        and (lyrics := (song.get("plainLyrics") or "").strip())
        and matches(parts, song.get("trackName") or "", song.get("artistName") or "")
    ]
    # Without an artist, different songs can share the title
    if not found or (len(parts) == 1 and not same_song(found)):
        return None
    return {"lyrics": found[0], "source": "lrclib.net"}


def get_lyrics_from_ovh(artist: str, title: str) -> Optional[Dict[str, Any]]:
    """
    Fetch lyrics from lyrics.ovh API.
    Returns a dictionary with lyrics, language, and source info.
    
    API docs: https://lyrics.ovh/
    
    Args:
        artist: Artist name
        title: Song title
        
    Returns:
        Dict with lyrics data or None if not found
    """
    if not artist or not title:
        return None
    
    try:
        # lyrics.ovh expects: GET /v1/{artist}/{title}
        api_url = f"{LYRICS_OVH_BASE_URL}/v1/{quote(artist, safe='')}/{quote(title, safe='')}"
        
        logger.info(f"Fetching lyrics from lyrics.ovh: {api_url}")
        
        response = requests.get(api_url, timeout=LYRICS_OVH_TIMEOUT)
        
        if response.status_code == 200:
            # lyrics.ovh returns JSON: {"lyrics": "..."}
            data = response.json()
            lyrics = data.get("lyrics", "").strip()
            
            if lyrics and len(lyrics) > 10:  # Basic validation
                language = detect_language(lyrics)
                
                return {
                    "lyrics": lyrics,
                    "language": language,
                    "source": "lyrics.ovh",
                    "artist": artist,
                    "title": title
                }
        elif response.status_code == 404:
            logger.info(f"No lyrics found for '{artist} - {title}' on lyrics.ovh")
        else:
            logger.warning(f"lyrics.ovh API returned status {response.status_code}")
            
    except requests.RequestException as e:
        logger.error(f"Failed to fetch lyrics from lyrics.ovh: {e}")
    except Exception as e:
        logger.error(f"Error fetching lyrics from lyrics.ovh: {e}")
    
    return None


def get_lyrics(title: str) -> Optional[Dict[str, Any]]:
    """
    Try each source in turn. A source that fails never stops the next one.

    Args:
        title: Song name, with or without the artist

    Returns:
        Dict with lyrics data or None if not found
    """
    artist, song_title = parse_artist_title_from_query(title)
    sources = [
        ("lrclib.net", lambda: get_lyrics_from_lrclib(title)),
        ("lyrics.ovh", lambda: get_lyrics_from_ovh(artist, song_title)),
        ("lyricsbangla.com", lambda: get_scraping_manager().get_lyrics_for_bengali(artist, song_title)),
    ]
    for name, look_up in sources:
        try:
            result = look_up()
        except Exception as exc:
            logger.warning(f"{name} failed: {exc}")
            continue
        if result and result.get("lyrics"):
            return result
        logger.info(f"No lyrics for '{title}' on {name}")
    return None


@app.post("/lyrics", response_model=LyricsResponse)
def get_lyrics_endpoint(req: LyricsRequest):
    """
    Get lyrics for a given video and title.
    Supports English and Bengali lyrics.
    """
    try:
        lyrics_info = get_lyrics(req.title)
        
        if not lyrics_info or not lyrics_info.get("lyrics"):
            # Return lyrics not found error with helpful message
            raise HTTPException(
                status_code=404, 
                detail="Lyrics not found. Please try a different song or check the artist/title format."
            )
        
        # Detect language (may not be perfect)
        detected_lang = detect_language(lyrics_info["lyrics"])
        lyrics_info["language"] = detected_lang
        
        logger.info(f"Retrieved lyrics for '{req.title}' in {detected_lang} from {lyrics_info['source']}")
        
        return LyricsResponse(
            lyrics=lyrics_info["lyrics"],
            language=lyrics_info["language"],
            source=lyrics_info["source"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting lyrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch lyrics: {str(e)}")


@app.post("/detect-language", response_model=LanguageDetectionResponse)
def detect_language_endpoint(req: TextRequest):
    """
    Detect the language of the given text.
    """
    try:
        detected_lang = detect_language(req.text)
        return LanguageDetectionResponse(
            language=detected_lang,
            confidence=0.9  # Placeholder - would be more sophisticated in real implementation
        )
    except Exception as e:
        logger.error(f"Error detecting language: {e}")
        raise HTTPException(status_code=500, detail=f"Language detection failed: {str(e)}")


@app.get("/health")
def health():
    """
    Health check endpoint.
    """
    return {"status": "ok"}


@app.on_event("startup")
async def startup_event():
    """Log startup message."""
    logger.info("Lyrics Service started")
    # Initialize scraper to trigger any startup validation
    try:
        manager = get_scraping_manager()
        logger.info(f"ScrapingManager initialized with {len(manager.scrapers)} scrapers")
    except Exception as e:
        logger.warning(f"Failed to initialize scraper: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Log shutdown message."""
    logger.info("Lyrics Service shutting down")
