"""
Scraping manager that orchestrates all lyric scrapers.
Provides unified interface for getting lyrics from multiple sources.
"""

import logging
import os
import json
import hashlib
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

from .base_scraper import BaseScraper
from .english_scraper import EnglishScraper
from .bengali_scraper import BengaliScraper

logger = logging.getLogger(__name__)


class ScrapingManager:
    """
    Manages all lyric scrapers and provides unified access.
    Implements caching and fallback mechanisms.
    """
    
    def __init__(self):
        """Initialize the scraping manager with all scrapers."""
        self.scrapers: List[BaseScraper] = [
            EnglishScraper(),
            BengaliScraper(),
        ]
        
        # Cache configuration
        self.cache_dir = os.path.expanduser("~/.karaoke/cache/lyrics")
        self.cache_expiry = timedelta(hours=24)
        self._ensure_cache_dir()
        
        logger.info(f"ScrapingManager initialized with {len(self.scrapers)} scrapers")
    
    def _ensure_cache_dir(self):
        """Ensure cache directory exists."""
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
        except Exception as e:
            logger.warning(f"Could not create cache directory: {e}")
    
    def _get_cache_key(self, artist: str, title: str, source: str) -> str:
        """
        Generate a cache key for a query.
        
        Args:
            artist: Artist name
            title: Song title
            source: Source identifier
            
        Returns:
            MD5 hash of the query
        """
        query = f"{artist}:{title}:{source}"
        return hashlib.md5(query.encode('utf-8')).hexdigest()
    
    def _get_cache_file(self, key: str) -> str:
        """Get the cache file path for a key."""
        return os.path.join(self.cache_dir, f"{key}.json")
    
    def _load_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Load cached lyrics if still valid.
        
        Args:
            key: Cache key
            
        Returns:
            Cached data or None if expired/missing
        """
        cache_file = self._get_cache_file(key)
        
        if not os.path.exists(cache_file):
            return None
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Check if cache has expired
            cached_time = datetime.fromtimestamp(data.get('timestamp', 0))
            if datetime.now() - cached_time > self.cache_expiry:
                logger.debug(f"Cache expired for key {key}")
                return None
            
            return data
        except Exception as e:
            logger.warning(f"Error loading cache for key {key}: {e}")
            return None
    
    def _save_cache(self, key: str, data: Dict[str, Any]):
        """
        Save lyrics to cache.
        
        Args:
            key: Cache key
            data: Lyrics data to cache
        """
        try:
            cache_file = self._get_cache_file(key)
            data['timestamp'] = datetime.now().timestamp()
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"Cached lyrics for key {key}")
        except Exception as e:
            logger.warning(f"Error saving cache for key {key}: {e}")
    
    def get_lyrics(self, artist: str, title: str, preferred_language: str = None) -> Optional[Dict[str, Any]]:
        """
        Get lyrics by trying all scrapers with caching.
        
        Args:
            artist: Artist name
            title: Song title
            preferred_language: Preferred language ('en' or 'bn')
            
        Returns:
            Dict with lyrics data or None if not found
        """
        if not title:
            return None
        
        # Clean inputs
        artist = artist.strip()
        title = title.strip()
        
        # Try each scraper
        for scraper in self.scrapers:
            # Skip if preferred language is specified and doesn't match
            if preferred_language:
                scraper_lang = 'en' if isinstance(scraper, EnglishScraper) else 'bn'
                if preferred_language != scraper_lang:
                    continue
            
            cache_key = self._get_cache_key(artist, title, scraper.name)
            
            # Try cache first
            cached = self._load_cache(cache_key)
            if cached:
                logger.info(f"Cache hit for '{artist} - {title}' from {scraper.name}")
                return cached
            
            # Scrape
            logger.info(f"Trying {scraper.name} for '{artist} - {title}'")
            result = scraper.search_lyrics(artist, title)
            
            if result:
                # Cache the result
                self._save_cache(cache_key, result)
                return result
        
        return None
    
    def get_lyrics_for_bengali(self, artist: str, title: str) -> Optional[Dict[str, Any]]:
        """
        Get Bengali lyrics specifically.
        
        Args:
            artist: Artist name
            title: Song title
            
        Returns:
            Dict with lyrics data or None if not found
        """
        return self.get_lyrics(artist, title, preferred_language='bn')
    
    def get_lyrics_for_english(self, artist: str, title: str) -> Optional[Dict[str, Any]]:
        """
        Get English lyrics specifically.
        
        Args:
            artist: Artist name
            title: Song title
            
        Returns:
            Dict with lyrics data or None if not found
        """
        return self.get_lyrics(artist, title, preferred_language='en')


# Global instance
_scraping_manager: Optional[ScrapingManager] = None


def get_scraping_manager() -> ScrapingManager:
    """
    Get the global scraping manager instance.
    
    Returns:
        ScrapingManager instance
    """
    global _scraping_manager
    
    if _scraping_manager is None:
        _scraping_manager = ScrapingManager()
    
    return _scraping_manager
