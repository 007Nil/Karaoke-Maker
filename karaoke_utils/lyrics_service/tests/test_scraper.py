"""
Tests for the lyrics service (lyrics.ovh-based and scraper modules).
"""

import pytest
from main import detect_language


class TestDetectLanguage:
    """Tests for the language detection functionality."""
    
    def test_detect_english(self):
        """Test language detection for English text."""
        from main import detect_language
        text = "Hello world, this is English text."
        assert detect_language(text) == "en"
    
    def test_detect_bengali(self):
        """Test language detection for Bengali text."""
        from main import detect_language
        text = "এটি বাংলা টেক্সট।"
        assert detect_language(text) == "bn"
    
    def test_detect_mixed_text(self):
        """Test language detection for mixed text."""
        from main import detect_language
        text = "Hello world এটি বাংলা।"
        # Should detect as Bengali due to Unicode range
        assert detect_language(text) in ["en", "bn"]
    
    def test_detect_empty_text(self):
        """Test language detection for empty text."""
        from main import detect_language
        assert detect_language("") == "en"
    
    def test_detect_none_text(self):
        """Test language detection for None text."""
        from main import detect_language
        assert detect_language(None) == "en"


class TestParseArtistTitle:
    """Tests for the artist/title parser."""
    
    def test_parse_artist_title_with_hyphen(self):
        """Test parsing 'Artist - Title' format."""
        from main import parse_artist_title_from_query
        artist, title = parse_artist_title_from_query("Queen - Bohemian Rhapsody")
        assert artist == "Queen"
        assert title == "Bohemian Rhapsody"
    
    def test_parse_artist_title_no_hyphen(self):
        """Test parsing title without artist."""
        from main import parse_artist_title_from_query
        artist, title = parse_artist_title_from_query("Bohemian Rhapsody")
        assert artist == ""
        assert title == "Bohemian Rhapsody"
    
    def test_parse_artist_title_with_spaces(self):
        """Test parsing with extra spaces."""
        from main import parse_artist_title_from_query
        artist, title = parse_artist_title_from_query("  Queen  -  Bohemian Rhapsody  ")
        assert artist == "Queen"
        assert title == "Bohemian Rhapsody"
    
    def test_parse_bengali_title(self):
        """Test parsing Bengali title."""
        from main import parse_artist_title_from_query
        artist, title = parse_artist_title_from_query("রুপম কুমার - আমার সাথে থাকো")
        assert artist == "রুপম কুমার"
        assert title == "আমার সাথে থাকো"
    
    def test_parse_empty_query(self):
        """Test parsing empty query."""
        from main import parse_artist_title_from_query
        artist, title = parse_artist_title_from_query("")
        assert artist == ""
        assert title == ""


class TestScrapers:
    """Tests for the scraper module."""
    
    def test_import_base_scraper(self):
        """Test importing base scraper."""
        from scraper.base_scraper import BaseScraper
        assert BaseScraper is not None
    
    def test_import_english_scraper(self):
        """Test importing English scraper."""
        from scraper.english_scraper import EnglishScraper
        assert EnglishScraper is not None
    
    def test_import_bengali_scraper(self):
        """Test importing Bengali scraper."""
        from scraper.bengali_scraper import BengaliScraper
        assert BengaliScraper is not None
    
    def test_import_scraping_manager(self):
        """Test importing scraping manager."""
        from scraper.scraping_manager import ScrapingManager, get_scraping_manager
        assert ScrapingManager is not None
        assert get_scraping_manager is not None
    
    def test_get_scraping_manager(self):
        """Test getting the global scraping manager."""
        from scraper.scraping_manager import get_scraping_manager
        manager = get_scraping_manager()
        assert manager is not None
        assert len(manager.scrapers) >= 2  # Should have at least English and Bengali
    
    def test_bengali_scraper_has_methods(self):
        """Test that Bengali scraper has required methods."""
        from scraper.bengali_scraper import BengaliScraper
        scraper = BengaliScraper()
        assert hasattr(scraper, 'search_lyrics')
        assert hasattr(scraper, 'extract_lyrics')
        assert hasattr(scraper, 'clean_lyrics')
    
    def test_english_scraper_has_methods(self):
        """Test that English scraper has required methods."""
        from scraper.english_scraper import EnglishScraper
        scraper = EnglishScraper()
        assert hasattr(scraper, 'search_lyrics')
        assert hasattr(scraper, 'extract_lyrics')
        assert hasattr(scraper, 'clean_lyrics')
    
    def test_clean_lyrics_removes_html(self):
        """Test that clean_lyrics removes HTML tags."""
        from scraper.base_scraper import BaseScraper
        # Create an instance of a concrete scraper for testing
        from scraper.english_scraper import EnglishScraper
        scraper = EnglishScraper()
        
        html = "<div>Hello <b>World</b></div>"
        cleaned = scraper.clean_lyrics(html)
        assert "Hello" in cleaned
        assert "World" in cleaned
        assert "<" not in cleaned
    
    def test_clean_lyrics_normalizes_whitespace(self):
        """Test that clean_lyrics normalizes whitespace."""
        from scraper.english_scraper import EnglishScraper
        scraper = EnglishScraper()
        
        # Test that multiple spaces are normalized to single space
        text = "Hello    World"
        cleaned = scraper.clean_lyrics(text)
        assert "Hello World" in cleaned
        assert "Hello    World" not in cleaned
        
        # Test that newlines are handled (single newlines become spaces)
        text2 = "Hello\nWorld"
        cleaned2 = scraper.clean_lyrics(text2)
        assert "Hello" in cleaned2
        assert "World" in cleaned2
    
    def test_bengali_unicode_handling(self):
        """Test that Bengali scraper handles Bengali Unicode."""
        from scraper.bengali_scraper import BengaliScraper
        scraper = BengaliScraper()
        
        # Test with Bengali text containing Unicode characters
        bengali_text = "আমার সাথে থাকো হে নাথ"
        assert any('\u0980' <= char <= '\u09FF' for char in bengali_text)
        
        # Clean should preserve Bengali text
        cleaned = scraper.clean_lyrics(bengali_text)
        assert cleaned == bengali_text
    
    def test_english_clean_lyrics(self):
        """Test cleaning English lyrics."""
        from scraper.english_scraper import EnglishScraper
        scraper = EnglishScraper()
        
        text = "  Hello World  "
        cleaned = scraper.clean_lyrics(text)
        assert cleaned == "Hello World"
    
    def test_bengali_clean_lyrics(self):
        """Test cleaning Bengali lyrics."""
        from scraper.bengali_scraper import BengaliScraper
        scraper = BengaliScraper()
        
        text = "  আমার সাথে থাকো  "
        cleaned = scraper.clean_lyrics(text)
        assert cleaned == "আমার সাথে থাকো"
