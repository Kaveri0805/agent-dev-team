"""Small text statistics helpers."""


def word_count(text: str) -> int:
    """Return the number of words in `text`."""
    return len(text.split(" "))


def char_count(text: str, include_spaces: bool = True) -> int:
    """Return the number of characters in `text`."""
    if include_spaces:
        return len(text)
    return len(text.replace(" ", ""))
