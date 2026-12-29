# Lyrics Service for Karaoke Maker

A FastAPI-based service that provides lyrics retrieval for the Karaoke Maker application.

## Features

- **Web Scraping**: Retrieves lyrics from English and Bengali lyrics websites
- **Language Detection**: Automatically detects English vs Bengali lyrics
- **Caching**: Prevents duplicate scraping with intelligent caching
- **Rate Limiting**: Respects website rate limits (30 requests/hour)

## Architecture

The lyrics service uses a modular architecture with separate scraper implementations:

```
lyrics_service/
├── main.py                    # FastAPI application, lrclib.net and lyrics.ovh
├── matching.py                # Strict comparison of song names
├── requirements.txt           # Python dependencies
├── scraper/                   # Scraper modules
│   ├── __init__.py           # Module exports
│   ├── base_scraper.py       # Base scraper class with common functionality
│   ├── english_scraper.py    # Lyrics.com scraper for English lyrics
│   ├── bengali_scraper.py    # LyricsBangla.com scraper for Bengali lyrics
│   ├── cache.py              # Caching system
│   └── scraping_manager.py   # Orchestrates all scrapers
└── tests/                     # Test suite
    ├── __init__.py
    ├── test_main.py          # API endpoint tests
    └── test_scraper.py       # Scraper module tests
```

## Installation

```bash
cd karaoke_utils/lyrics_service
pip install -r requirements.txt
```

## Running the Service

```bash
# Development with auto-reload
uvicorn main:app --reload --port 8004

# Production
uvicorn main:app --host 0.0.0.0 --port 8004
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GENIUS_API_TOKEN` | Genius API token for lyrics lookup | None |
| `LYRICS_COM_URL` | Lyrics.com base URL | https://www.lyrics.com |
| `LYRICS_BANGLA_URL` | LyricsBangla.com base URL | https://www.lyricsbangla.com |

## API Endpoints

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

### POST /lyrics

Retrieve lyrics for a video.

**Request Body:**
```json
{
  "video_url": "https://www.youtube.com/watch?v=...",
  "title": "Song Title"
}
```

**Response (Success):**
```json
{
  "lyrics": "Full lyrics text here...",
  "language": "en",
  "source": "lyrics.com"
}
```

**Response (Not Found):**
```json
{
  "detail": "Lyrics not found. Please try a different song or check if the video has subtitles."
}
```

### POST /detect-language

Detect the language of text.

**Request Body:**
```json
{
  "text": "Your text here"
}
```

**Response:**
```json
{
  "language": "en",
  "confidence": 0.9
}
```

## Sources

Tried in this order; the first real match wins:

1. lrclib.net
2. lyrics.ovh (needs an artist)
3. LyricsBangla.com (scraper, offline at the moment)

## Usage

### From the FastAPI service

The service is automatically used by the karaoke_driver when processing karaoke jobs.

### As a library

```python
from scraper.scraping_manager import get_scraping_manager

manager = get_scraping_manager()

# Get lyrics for any song
result = manager.get_lyrics(
    title="Bole Choudhury",
    video_url="https://youtube.com/watch?v=..."
)

if result:
    print(f"Lyrics: {result['lyrics']}")
    print(f"Language: {result['language']}")
    print(f"Source: {result['source']}")
```

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_scraper.py -v

# Run tests with coverage
pytest tests/ --cov=scraper --cov-report=html
```

## Error Handling

The service handles various error scenarios gracefully:

1. **Network errors**: Short timeouts and no retries; the next source is tried
2. **Rate limiting**: Waits when limit is reached (max 30 requests/hour)
3. **Content not found**: Returns 404 with helpful message
4. **Scraping failures**: Gracefully falls back to next source
5. **Cache errors**: Continues operation without cache if unavailable

## Caching

The service uses a file-based cache to avoid repeated scraping:

- **Cache location**: `~/.karaoke/cache/lyrics/`
- **Cache expiry**: 24 hours
- **Cache key**: MD5 hash of query + source

## Contributing

1. Add new scraper in `scraper/` directory
2. Implement all required abstract methods
3. Add tests in `tests/test_scraper.py`
4. Update `scraping_manager.py` to include new scraper
5. Run tests before committing

## License

MIT License
