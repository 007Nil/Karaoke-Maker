"""Tests for the order of the lyrics sources and for matching songs strictly."""
from unittest.mock import MagicMock, patch

import pytest
import requests

import main
from matching import matches, split_name
from scraper.bengali_scraper import BengaliScraper


@pytest.mark.parametrize("name,parts", [
    ("Coldplay - Yellow", ["Coldplay", "Yellow"]),
    ("Coldplay - Yellow (Official Music Video) (2)", ["Coldplay", "Yellow"]),
    ("Coldplay - Yellow [4K] - Remastered 2011", ["Coldplay", "Yellow"]),
    ("Sajnaa - Cover", ["Sajnaa"]),
    ("Tomar Priyo Ritu Barsha Tai", ["Tomar Priyo Ritu Barsha Tai"]),
    ("Song  Singer  Official Video", ["Song", "Singer"]),  # "|" is removed from folder names
    ("Simple Minds - Don't You (Forget About Me)", ["Simple Minds", "Don't You (Forget About Me)"]),
    ("Madonna - Music", ["Madonna", "Music"]),
    ("Smashing Pumpkins - 1979", ["Smashing Pumpkins", "1979"]),
    ("Jay-Z - Encore", ["Jay-Z", "Encore"]),
    (" - ", []),
])
def test_split_name(name, parts):
    assert split_name(name) == parts


@pytest.mark.parametrize("name,title,artist,expected", [
    ("Coldplay - Yellow", "Yellow (Live)", "Coldplay", True),
    ("Yellow - Coldplay", "Yellow", "Coldplay", True),
    ("ACDC - TNT", "T.N.T.", "AC/DC", True),
    ("Rashid Khan - Sajnaa", "Sajnaa", "Rashid Khan & Arpita Chatterjee", True),
    ("Coldplay - Yellow", "Yellow", "Someone Else", False),
    ("Coldplay - Yellow", "Yellow Submarine", "Coldplay", False),
    ("Sajnaa", "O Sajnaa", "Himesh Reshammiya", False),
    ("আমার গান", "আমার গান", "শিল্পী", True),
    ("আমার গান", "আমার গুন", "শিল্পী", False),  # only a vowel sign differs
    ("Coldplay - Yellow", "", "", False),
])
def test_matches(name, title, artist, expected):
    assert matches(split_name(name), title, artist) is expected


def song(title, artist, lyrics, instrumental=False):
    return {"trackName": title, "artistName": artist, "plainLyrics": lyrics, "instrumental": instrumental}


def search(name, *songs):
    reply = MagicMock(status_code=200, json=lambda: list(songs))
    with patch("main.requests.get", return_value=reply) as get:
        return main.get_lyrics_from_lrclib(name), get


def test_lrclib_returns_the_matching_song_only():
    result, get = search(
        "Coldplay - Yellow (Official Video)",
        song("Yellow", "Someone Else", "wrong artist"),
        song("Yellow", "Coldplay", None, instrumental=True),
        song("Yellow", "Coldplay", "  "),
        song("Yellow", "Coldplay", "look at\nthe stars"),
    )
    assert result == {"lyrics": "look at\nthe stars", "source": "lrclib.net"}
    assert get.call_args[1]["params"] == {"q": "Coldplay Yellow"}
    assert get.call_args[1]["headers"] == {"User-Agent": "KaraokeMaker/1.0"}


def test_lrclib_finds_a_title_without_artist():
    result, get = search("Amar Gaan (2)", song("Amar Gaan", "A", "one two three"), song("Amar Gaan", "B", "one two four"),
                         song("Amar Gaan", "C", "এক দুই"))
    assert result["lyrics"] == "one two three"
    assert get.call_args[1]["params"] == {"track_name": "Amar Gaan"}


def test_lrclib_does_not_guess_between_songs_with_the_same_title():
    result, _ = search("Hello", song("Hello", "A", "one two three"), song("Hello", "B", "four five six"))
    assert result is None


def test_sources_are_tried_in_order():
    calls = []

    def source(name, result=None, error=None):
        def look_up(*_args):
            calls.append(name)
            if error:
                raise error
            return result
        return look_up

    manager = MagicMock()
    manager.get_lyrics_for_bengali.side_effect = source("bangla", {"lyrics": "la", "source": "bangla"})
    with patch("main.get_scraping_manager", return_value=manager), \
         patch("main.get_lyrics_from_ovh", side_effect=source("ovh")), \
         patch("main.get_lyrics_from_lrclib", side_effect=source("lrclib", error=requests.Timeout())):
        assert main.get_lyrics("Artist - Song")["source"] == "bangla"
        assert calls == ["lrclib", "ovh", "bangla"]
        manager.get_lyrics_for_bengali.side_effect = source("bangla", error=ValueError())
        assert main.get_lyrics("Artist - Song") is None

    calls.clear()
    with patch("main.get_lyrics_from_ovh", side_effect=source("ovh")), \
         patch("main.get_lyrics_from_lrclib", side_effect=source("lrclib", {"lyrics": "la"})):
        assert main.get_lyrics("Artist - Song") == {"lyrics": "la"}
    assert calls == ["lrclib"]


def test_bad_answers_and_timeouts_are_misses():
    with patch("main.requests.get", side_effect=requests.ConnectionError()), \
         patch("main.get_scraping_manager") as manager:
        manager.return_value.get_lyrics_for_bengali.return_value = None
        assert main.get_lyrics("Artist - Song") is None
    for reply in (MagicMock(json=MagicMock(side_effect=ValueError())),
                  MagicMock(raise_for_status=MagicMock(side_effect=requests.HTTPError("429")))):
        with patch("main.requests.get", return_value=reply), pytest.raises((ValueError, requests.HTTPError)):
            main.get_lyrics_from_lrclib("Artist - Song")  # get_lyrics turns this into a miss


def test_all_timeouts_together_stay_below_the_driver_timeout():
    scraper = 2 * sum(BengaliScraper.TIMEOUT) + BengaliScraper.MIN_REQUEST_INTERVAL  # search and song page
    assert sum(main.LRCLIB_TIMEOUT) + sum(main.LYRICS_OVH_TIMEOUT) + scraper <= 25


def test_scraper_makes_one_request_when_the_site_is_offline():
    scraper = BengaliScraper()
    scraper.session = MagicMock()
    scraper.session.get.side_effect = requests.exceptions.SSLError()
    assert scraper.search_lyrics("", "Amar Gaan") is None
    scraper.session.get.assert_called_once()
    assert scraper.session.get.call_args[1]["timeout"] == BengaliScraper.TIMEOUT


@pytest.mark.parametrize("artist,title,url", [
    ("Singer", "Amar Gaan", "https://www.lyricsbangla.com/song/2"),
    ("", "Amar Gaan", "https://www.lyricsbangla.com/song/2"),
    ("Other", "Amar Gaan", None),
    ("Singer", "Gaan", None),
])
def test_scraper_never_guesses(artist, title, url):
    html = '<a href="/song/1">Singer - Something</a><a href="/song/2?x=1">Amar Gaan - Singer</a>'
    assert BengaliScraper()._parse_search_results(html, artist, title) == url


def test_cleaned_lyrics_keep_their_lines():
    assert BengaliScraper.clean_lyrics("one  two \n three") == "one two\nthree"
