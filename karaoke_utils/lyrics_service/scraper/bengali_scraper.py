"""
Bengali lyrics scraper using LyricsBangla.com.
"""

import logging
import re
from typing import Optional, Dict, Any
from urllib.parse import quote_plus, urljoin

from matching import matches, split_name

from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class BengaliScraper(BaseScraper):
    """
    Scraper for LyricsBangla.com - Bengali lyrics website.
    Handles Bengali Unicode (UTF-8) properly.
    """
    
    def __init__(self):
        """Initialize the Bengali scraper."""
        super().__init__(
            base_url="https://www.lyricsbangla.com",
            name="BengaliScraper"
        )
    
    def search_lyrics(self, artist: str, title: str) -> Optional[Dict[str, Any]]:
        """
        Search for Bengali lyrics on LyricsBangla.com.
        
        Args:
            artist: Artist name (can be in Bengali or English)
            title: Song title (can be in Bengali or English)
            
        Returns:
            Dict with lyrics data or None if not found
        """
        if not title:
            return None
        
        # Construct search URL - try both English and Bengali formats
        search_query = f"{artist} {title}".strip()
        
        # For Bengali text, URL encode properly
        try:
            # Try with UTF-8 encoding directly
            search_url = f"{self.base_url}/search.php?search={quote_plus(search_query.encode('utf-8'))}"
        except Exception:
            # Fallback to simple encoding
            search_url = f"{self.base_url}/search.php?search={quote_plus(search_query)}"
        
        logger.info(f"{self.name}: Searching for '{search_query}' at {search_url}")
        
        html = self._make_request(search_url)
        
        if not html:
            logger.warning(f"{self.name}: No search results for '{search_query}'")
            return None
        
        # Parse search results
        song_url = self._parse_search_results(html, artist, title)
        
        if not song_url:
            logger.info(f"{self.name}: No matching song found in search results")
            return None
        
        # Fetch the actual lyrics page
        logger.info(f"{self.name}: Fetching lyrics from {song_url}")
        lyrics_html = self._make_request(song_url)
        
        if not lyrics_html:
            logger.warning(f"{self.name}: Could not fetch lyrics page at {song_url}")
            return None
        
        # Extract lyrics from the page
        lyrics = self.extract_lyrics(lyrics_html)
        
        if not lyrics:
            logger.warning(f"{self.name}: Could not extract lyrics from {song_url}")
            return None
        
        return {
            "lyrics": lyrics,
            "language": "bn",
            "source": "lyricsbangla.com",
            "artist": artist,
            "title": title,
            "url": song_url
        }
    
    def _parse_search_results(self, html: str, artist: str, title: str) -> Optional[str]:
        """
        Parse search results page to find the best matching song URL.
        
        Args:
            html: Search results HTML
            artist: Artist name to match
            title: Song title to match
            
        Returns:
            URL to song lyrics or None if not found
        """
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, 'html.parser')
        
        results = []
        
        # LyricsBangla.com typically uses a specific structure
        # Look for song result containers
        # Common patterns:
        # - <a> tags with href containing /song/
        # - List items with song links
        
        # Try to find links that look like song URLs
        for link in soup.find_all('a', href=re.compile(r'/song/', re.IGNORECASE)):
            href = link.get('href')
            title_text = link.get_text(strip=True)
            
            if href and title_text:
                # Build full URL
                full_url = href if href.startswith('http') else urljoin(self.base_url, href)
                results.append({
                    'url': full_url,
                    'title': title_text
                })
        
        # Also check for other common patterns
        if not results:
            for link in soup.find_all('a', href=re.compile(r'/lyrics/', re.IGNORECASE)):
                href = link.get('href')
                title_text = link.get_text(strip=True)
                
                if href and title_text:
                    full_url = href if href.startswith('http') else urljoin(self.base_url, href)
                    results.append({
                        'url': full_url,
                        'title': title_text
                    })
        
        if not results:
            # Last resort: find any link that contains song information
            for link in soup.find_all('a'):
                href = link.get('href')
                if href and ('song' in href.lower() or 'lyrics' in href.lower()):
                    title_text = link.get_text(strip=True)
                    if title_text:
                        full_url = href if href.startswith('http') else urljoin(self.base_url, href)
                        results.append({
                            'url': full_url,
                            'title': title_text
                        })
        
        if not results:
            return None
        
        # A link reads "Song - Artist" or only "Song"; never guess
        wanted = [name for name in (artist, title) if name]
        for result in results:
            link_parts = split_name(result['title'])
            for i, part in enumerate(link_parts):
                if matches(wanted, part, " & ".join(link_parts[:i] + link_parts[i + 1:])):
                    return self._clean_song_url(result['url'])
        
        return None
    
    def _clean_song_url(self, url: str) -> str:
        """Clean up a song URL to the proper format."""
        # Remove any tracking or session parameters
        if '?' in url:
            url = url.split('?')[0]
        return url
    
    def extract_lyrics(self, html: str) -> Optional[str]:
        """
        Extract lyrics from a LyricsBangla.com song page.
        Handles Bengali Unicode (UTF-8) properly.
        
        Args:
            html: HTML content of the song page
            
        Returns:
            Extracted lyrics or None if not found
        """
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Try multiple selectors for lyrics content
        # LyricsBangla.com typically uses these patterns:
        # - <div> with class containing 'lyrics'
        # - <pre> tag with lyrics
        # - <p> tags with song lyrics
        
        lyrics_selectors = [
            ('div', {'class': re.compile(r'lyrics?', re.IGNORECASE)}),
            ('pre', {'class': re.compile(r'lyrics?', re.IGNORECASE)}),
            ('div', {'id': re.compile(r'lyrics?', re.IGNORECASE)}),
            ('pre', {'id': re.compile(r'lyrics?', re.IGNORECASE)}),
        ]
        
        for tag, attrs in lyrics_selectors:
            elements = soup.find_all(tag, attrs) if isinstance(attrs.get('class'), re.Pattern) else [soup.find(tag, attrs)]
            
            # Handle both single and multiple elements
            for element in elements if hasattr(elements, '__iter__') and not isinstance(elements, (str, bytes)) else [soup.find(tag, attrs)]:
                if element is None:
                    continue
                lyrics = element.get_text('\n', strip=False)
                
                # Clean up the lyrics
                lyrics = self.clean_lyrics(lyrics)
                
                # Validate that we got actual lyrics
                if lyrics and len(lyrics) > 20:
                    logger.info(f"{self.name}: Successfully extracted lyrics ({len(lyrics)} chars)")
                    return lyrics
        
        # Fallback: look for any text content that looks like lyrics
        # Look for content with Bengali characters (Unicode range \u0980-\u09FF)
        for element in soup.find_all(['p', 'div', 'pre', 'span']):
            text = element.get_text('\n', strip=False)
            # Check if it contains Bengali characters
            if text and any('\u0980' <= char <= '\u09FF' for char in text):
                lyrics = self.clean_lyrics(text)
                if lyrics and len(lyrics) > 20:
                    logger.info(f"{self.name}: Fallback extraction successful ({len(lyrics)} chars)")
                    return lyrics
        
        # Another fallback: look for the largest text block with Bengali characters
        max_size = 0
        best_lyrics = None
        
        for element in soup.find_all(['p', 'div', 'pre', 'span', 'article']):
            text = element.get_text('\n', strip=False)
            # Check for Bengali characters
            has_bengali = any('\u0980' <= char <= '\u09FF' for char in text)
            if has_bengali and len(text) > max_size:
                max_size = len(text)
                best_lyrics = text
        
        if best_lyrics:
            lyrics = self.clean_lyrics(best_lyrics)
            if lyrics:
                logger.info(f"{self.name}: Largest block extraction ({len(lyrics)} chars)")
                return lyrics
        
        logger.warning(f"{self.name}: Could not find lyrics in HTML")
        return None
