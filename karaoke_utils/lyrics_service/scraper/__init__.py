"""
Scraper module for lyrics service.
Provides web scraping functionality for English and Bengali lyrics.
"""

from .base_scraper import BaseScraper
from .english_scraper import EnglishScraper
from .bengali_scraper import BengaliScraper
from .scraping_manager import get_scraping_manager, ScrapingManager

__all__ = [
    'BaseScraper',
    'EnglishScraper',
    'BengaliScraper',
    'ScrapingManager',
    'get_scraping_manager',
]
