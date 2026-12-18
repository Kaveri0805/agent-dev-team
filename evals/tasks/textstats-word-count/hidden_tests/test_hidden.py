import pytest
from textstats import word_count


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hello,  world !", 2),
        ("", 0),
        ("   ", 0),
        ("don't stop", 2),
        ("one\ttwo\nthree", 3),
        ("version 2 is out", 4),
        ("...", 0),
    ],
)
def test_word_count(text: str, expected: int) -> None:
    assert word_count(text) == expected
