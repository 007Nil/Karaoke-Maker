"""
Tests for the lyrics service API endpoints using lyrics.ovh.
"""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from main import app, get_lyrics_from_ovh, detect_language, parse_artist_title_from_query

client = TestClient(app)


class TestHealth:
    """Tests for the health check endpoint."""
    
    def test_health_check(self):
        """Test that health endpoint returns ok status."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


class TestDetectLanguage:
    """Tests for the language detection endpoint."""
    
    def test_detect_english(self):
        """Test language detection for English text."""
        response = client.post("/detect-language", json={"text": "Hello world, this is English text."})
        assert response.status_code == 200
        data = response.json()
        assert data["language"] == "en"
    
    def test_detect_bengali(self):
        """Test language detection for Bengali text."""
        response = client.post("/detect-language", json={"text": "এটি বাংলা টেক্সট।"})
        assert response.status_code == 200
        data = response.json()
        assert data["language"] == "bn"
    
    def test_detect_mixed_text(self):
        """Test language detection for mixed text."""
        response = client.post("/detect-language", json={"text": "Hello world এটি বাংলা।"})
        assert response.status_code == 200
        data = response.json()
        # Should detect as Bengali due to Unicode range
        assert data["language"] in ["en", "bn"]


class TestParseArtistTitle:
    """Tests for the artist/title parser."""
    
    def test_parse_artist_title_with_hyphen(self):
        """Test parsing 'Artist - Title' format."""
        artist, title = parse_artist_title_from_query("Queen - Bohemian Rhapsody")
        assert artist == "Queen"
        assert title == "Bohemian Rhapsody"
    
    def test_parse_artist_title_no_hyphen(self):
        """Test parsing title without artist."""
        artist, title = parse_artist_title_from_query("Bohemian Rhapsody")
        assert artist == ""
        assert title == "Bohemian Rhapsody"
    
    def test_parse_artist_title_with_spaces(self):
        """Test parsing with extra spaces."""
        artist, title = parse_artist_title_from_query("  Queen  -  Bohemian Rhapsody  ")
        assert artist == "Queen"
        assert title == "Bohemian Rhapsody"
    
    def test_parse_bengali_title(self):
        """Test parsing Bengali title."""
        artist, title = parse_artist_title_from_query("রুপম কুমার - আমার সাথে থাকো")
        assert artist == "রুপম কুমার"
        assert title == "আমার সাথে থাকো"


class TestLyricsEndpoint:
    """Tests for the lyrics endpoint."""
    
    def test_lyrics_endpoint_invalid_request(self):
        """Test lyrics endpoint with invalid request."""
        response = client.post("/lyrics", json={})
        assert response.status_code == 422
    
    def test_lyrics_endpoint_missing_video_url(self):
        """Test lyrics endpoint with missing video_url."""
        response = client.post("/lyrics", json={"title": "Test Song"})
        assert response.status_code == 422
    
    def test_lyrics_endpoint_missing_title(self):
        """Test lyrics endpoint with missing title."""
        response = client.post("/lyrics", json={"video_url": "https://youtube.com/watch?v=test"})
        assert response.status_code == 422
    
    @patch('main.get_lyrics', return_value=None)
    def test_lyrics_endpoint_not_found(self, _mock_get_lyrics):
        """Test lyrics endpoint when no source has the song."""
        response = client.post("/lyrics", json={"video_url": "not-a-url", "title": "Test"})
        assert response.status_code == 404


class TestDetectLanguageEndpoint:
    """Tests for the detect-language endpoint."""
    
    def test_detect_language_endpoint_invalid_request(self):
        """Test detect-language endpoint with invalid request."""
        response = client.post("/detect-language", json={})
        assert response.status_code == 422
    
    def test_detect_language_endpoint_empty_text(self):
        """Test detect-language endpoint with empty text."""
        response = client.post("/detect-language", json={"text": ""})
        assert response.status_code == 200
        data = response.json()
        assert data["language"] == "en"
