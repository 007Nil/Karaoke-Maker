"""Compare song names strictly: no lyrics are better than the wrong lyrics."""
import re
import unicodedata

# Two spaces count too: a "|" is removed when a song's folder is named
_SEPARATOR = re.compile(r"\s+[-–—~]\s*|\s*[-–—~]\s+|\s*\|\s*|\s{2,}")
_LABEL = r"official|video|audio|lyrics?|lyrical|cover|live|hd|hq|4k|remaster(?:ed)?|visuali[sz]er"
_HAS_LABEL = re.compile(rf"\b(?:{_LABEL})\b", re.IGNORECASE)
_ONLY_LABELS = re.compile(rf"(?:\b(?:{_LABEL}|music|full|song|version|\d+)\b\W*)+", re.IGNORECASE)
_BRACKETS = re.compile(r"[(\[]([^()\[\]]*)[)\]]")
_ARTISTS = re.compile(r"[,&;/+]|\b(?:feat|ft|featuring)\b\.?", re.IGNORECASE)


def _is_label(text: str) -> bool:
    return bool(_HAS_LABEL.search(text) and _ONLY_LABELS.fullmatch(text.strip()))


def split_name(name: str) -> list[str]:
    """Parts of "Artist - Song", without endings such as (Official Video), (2) or - Cover."""
    name = _BRACKETS.sub(
        lambda m: "" if m[1].strip().isdigit() or _is_label(m[1]) else m[0], name.strip()
    )
    parts = [part.strip() for part in _SEPARATOR.split(name.strip())]
    return [part for part in parts if _key(part) and not _is_label(part)]


def _key(text: str) -> str:
    """Letters, their marks (Bengali vowel signs) and digits only."""
    text = unicodedata.normalize("NFC", text.casefold())
    return "".join(char for char in text if unicodedata.category(char)[0] in "LMN")


def _artists(text: str) -> set[str]:
    return {_key(text), *map(_key, _ARTISTS.split(text))} - {""}


def matches(parts: list[str], title: str, artist: str) -> bool:
    """Whether a search result is the song. Names may be "Artist - Song" or "Song - Artist"."""
    wanted = _key("".join(split_name(title)))
    for i, part in enumerate(parts):
        if wanted and _key(part) == wanted:
            others = parts[:i] + parts[i + 1:]
            if not others or any(_artists(other) & _artists(artist) for other in others):
                return True
    return False


def _script(text: str) -> str:
    letter = next((char for char in text if char.isalpha()), "")
    return unicodedata.name(letter, "").split(" ")[0]


def same_song(texts: list[str]) -> bool:
    """Whether lyrics with the same title belong to one song. Only texts in the
    script of the first one (Bengali, Latin) can be compared with it."""
    first = set(texts[0].casefold().split())
    for text in texts[1:]:
        words = set(text.casefold().split())
        if _script(text) == _script(texts[0]) and len(first & words) < min(len(first), len(words)) / 2:
            return False
    return True
