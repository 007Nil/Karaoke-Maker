"""
Base scraper class with common functionality for all lyric scrapers.
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from requests.exceptions import RequestException
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """
    Abstract base class for all lyric scrapers.
    Provides common functionality like request handling, rate limiting, and caching.
    """
    
    # Rate limiting configuration
    MIN_REQUEST_INTERVAL = 1.0  # Minimum seconds between requests
    TIMEOUT = (2, 2)  # Connect and read, in seconds; the site is a last resort
    
    def __init__(self, base_url: str, name: str):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL of the lyrics website
            name: Name of the scraper for logging
        """
        self.base_url = base_url
        self.name = name
        self._last_request_time = 0
        self.session = None  # Will be initialized on first use
        
    def _initialize_session(self):
        """Initialize requests session with common headers."""
        import requests
        
        session = requests.Session()
        
        # Common headers to mimic a browser
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                         '(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
        self.session = session
        return session
    
    def _rate_limit(self):
        """Enforce minimum interval between requests."""
        current_time = time.time()
        elapsed = current_time - self._last_request_time
        
        if elapsed < self.MIN_REQUEST_INTERVAL:
            wait_time = self.MIN_REQUEST_INTERVAL - elapsed
            logger.debug(f"{self.name}: Rate limiting, waiting {wait_time:.2f}s")
            time.sleep(wait_time)
        
        self._last_request_time = time.time()
    
    def _make_request(self, url: str, params: Optional[Dict] = None) -> Optional[str]:
        """
        Make one HTTP request.
        
        Args:
            url: URL to request
            params: Optional query parameters
            
        Returns:
            Response text or None if failed
        """
        if not self.session:
            self._initialize_session()
        
        try:
            self._rate_limit()
            response = self.session.get(url, params=params, timeout=self.TIMEOUT)
            response.raise_for_status()
            return response.text
        except RequestException as e:
            logger.warning(f"{self.name}: Request failed: {e}")
            return None
    
    @abstractmethod
    def search_lyrics(self, artist: str, title: str) -> Optional[Dict[str, Any]]:
        """
        Search for lyrics by artist and title.
        
        Args:
            artist: Artist name
            title: Song title
            
        Returns:
            Dict with lyrics data or None if not found
        """
        pass
    
    @abstractmethod
    def extract_lyrics(self, html: str) -> Optional[str]:
        """
        Extract lyrics from HTML content.
        
        Args:
            html: HTML content to parse
            
        Returns:
            Extracted lyrics or None if not found
        """
        pass
    
    @staticmethod
    def clean_lyrics(lyrics: str) -> str:
        """
        Clean up lyrics text by removing extra whitespace and formatting.
        
        Args:
            lyrics: Raw lyrics text
            
        Returns:
            Cleaned lyrics text
        """
        if not lyrics:
            return ""
        
        # Remove HTML tags
        import re
        lyrics = re.sub(r'<[^>]+>', '', lyrics)
        
        # Normalize whitespace, but keep the lines
        lyrics = re.sub(r'[^\S\n]+', ' ', lyrics)
        
        # Remove leading/trailing whitespace from each line
        lines = lyrics.split('\n')
        lines = [line.strip() for line in lines]
        lyrics = '\n'.join(lines)
        
        # Remove extra blank lines
        lyrics = re.sub(r'\n\s*\n', '\n\n', lyrics)
        
        # Strip overall
        lyrics = lyrics.strip()
        
        return lyrics
