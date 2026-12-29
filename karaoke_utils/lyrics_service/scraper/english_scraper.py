"""
English lyrics scraper using Lyrics.com.
"""

import logging
import re
from typing import Optional, Dict, Any
from urllib.parse import quote_plus

from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class EnglishScraper(BaseScraper):
    """
    Scraper for Lyrics.com - popular English lyrics website.
    """
    
    def __init__(self):
        """Initialize the English scraper."""
        super().__init__(
            base_url="https://www.lyrics.com",
            name="EnglishScraper"
        )
    
    def search_lyrics(self, artist: str, title: str) -> Optional[Dict[str, Any]]:
        """
        Search for English lyrics on Lyrics.com.
        
        Args:
            artist: Artist name
            title: Song title
            
        Returns:
            Dict with lyrics data or None if not found
        """
        if not artist or not title:
            return None
        
        # Try to search using the lyrics.com search endpoint
        search_url = f"{self.base_url}/search.php"
        search_query = f"{artist} {title}"
        
        logger.info(f"{self.name}: Searching for '{search_query}'")
        
        # Search on Lyrics.com
        params = {'search': search_query}
        html = self._make_request(search_url, params)
        
        if not html:
            logger.warning(f"{self.name}: No search results for '{search_query}'")
            return None
        
        # Parse search results to find the best match
        song_url = self._parse_search_results(html, artist, title)
        
        if not song_url:
            logger.info(f"{self.name}: No matching song found in search results")
            return None
        
        # Fetch the actual lyrics page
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
            "language": "en",
            "source": "lyrics.com",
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
        import re
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Find search results table
        results = []
        
        # Look for results in the main content area
        table = soup.find('table', class_='tdata')
        if table:
            for row in table.find_all('tr'):
                link = row.find('a')
                if link and link.get('href'):
                    href = link.get('href')
                    # Only include song results, not artist pages
                    if '/lyric/' in href or '/lyric/' in href:
                        song_title = link.get_text(strip=True)
                        results.append({
                            'url': href if href.startswith('http') else urljoin(self.base_url, href),
                            'title': song_title
                        })
        
        if not results:
            # Fallback: look for any lyric links
            for link in soup.find_all('a', href=re.compile(r'/lyric/')):
                href = link.get('href')
                title_text = link.get_text(strip=True)
                if href and title_text:
                    results.append({
                        'url': href if href.startswith('http') else urljoin(self.base_url, href),
                        'title': title_text
                    })
        
        if not results:
            return None
        
        # Find the best match
        artist_lower = artist.lower()
        title_lower = title.lower()
        
        for result in results:
            result_title = result['title'].lower()
            # Simple matching: check if artist and title are in the result
            if artist_lower in result_title or title_lower in result_title:
                # Clean up the URL
                return self._clean_song_url(result['url'])
        
        # If no exact match, return the first result (best effort)
        return self._clean_song_url(results[0]['url'])
    
    def _clean_song_url(self, url: str) -> str:
        """Clean up a song URL to the proper format."""
        # Lyrics.com URLs often have extra path components
        # We want to ensure we have the direct lyric URL
        if '/lyric/' in url:
            # Extract the song ID and clean up
            match = re.search(r'/lyric/(\d+)', url)
            if match:
                return f"{self.base_url}/lyric/{match.group(1)}"
        
        return url
    
    def extract_lyrics(self, html: str) -> Optional[str]:
        """
        Extract lyrics from a Lyrics.com song page.
        
        Args:
            html: HTML content of the song page
            
        Returns:
            Extracted lyrics or None if not found
        """
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Try multiple selectors for lyrics content
        lyrics_selectors = [
            ('pre', {'id': 'lyric-text'}),
            ('div', {'id': 'lyric-body-text'}),
            ('div', {'class': 'lyric-body'}),
            ('div', {'id': 'lyrics'}),
            ('pre', {'class': 'lyricarea'}),
        ]
        
        for tag, attrs in lyrics_selectors:
            element = soup.find(tag, attrs)
            if element:
                # Get text content
                lyrics = element.get_text('\n', strip=False)
                
                # Clean up the lyrics
                lyrics = self.clean_lyrics(lyrics)
                
                # Validate that we got actual lyrics
                if lyrics and len(lyrics) > 20:
                    logger.info(f"{self.name}: Successfully extracted lyrics ({len(lyrics)} chars)")
                    return lyrics
        
        # Fallback: look for any pre or div with substantial text
        for tag in ['pre', 'div']:
            for element in soup.find_all(tag):
                text = element.get_text('\n', strip=False)
                # Check if it looks like lyrics (has line breaks, isn't too short)
                if text and '\n' in text and len(text) > 50:
                    lyrics = self.clean_lyrics(text)
                    if lyrics:
                        logger.info(f"{self.name}: Fallback extraction successful ({len(lyrics)} chars)")
                        return lyrics
        
        logger.warning(f"{self.name}: Could not find lyrics in HTML")
        return None
