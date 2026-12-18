"""Small text statistics helpers."""

import re
from collections import Counter

_WORD = re.compile(r"[A-Za-z0-9]+")


def word_count(text: str) -> int:
    """Return the number of words in `text`."""
    return len(_WORD.findall(text))


def char_count(text: str, include_spaces: bool = True) -> int:
    """Return the number of characters in `text`."""
    if include_spaces:
        return len(text)
    return len(text.replace(" ", ""))


def top_words(text: str, n: int) -> list[tuple[str, int]]:
    """Return the `n` most common words, most common first, ties alphabetical."""
    if n < 1:
        raise ValueError("n must be at least 1")
    counts = Counter(word.lower() for word in _WORD.findall(text))
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:n]
