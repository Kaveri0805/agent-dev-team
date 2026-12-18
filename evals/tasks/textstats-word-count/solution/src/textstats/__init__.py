"""Small text statistics helpers."""

import re

_WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)*")


def word_count(text: str) -> int:
    """Return the number of words in `text`."""
    return len(_WORD.findall(text))


def char_count(text: str, include_spaces: bool = True) -> int:
    """Return the number of characters in `text`."""
    if include_spaces:
        return len(text)
    return len(text.replace(" ", ""))
