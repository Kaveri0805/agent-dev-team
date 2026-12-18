import pytest
from textstats import top_words


def test_most_common_first() -> None:
    assert top_words("b a b c b a", 2) == [("b", 3), ("a", 2)]


def test_case_insensitive_and_lowercase() -> None:
    assert top_words("The the THE cat", 1) == [("the", 3)]


def test_ties_alphabetical() -> None:
    assert top_words("pear apple fig", 3) == [("apple", 1), ("fig", 1), ("pear", 1)]


def test_n_larger_than_vocabulary() -> None:
    assert top_words("one two", 10) == [("one", 1), ("two", 1)]


def test_punctuation_ignored() -> None:
    assert top_words("hi, hi! hi.", 1) == [("hi", 3)]


@pytest.mark.parametrize("n", [0, -1])
def test_invalid_n(n: int) -> None:
    with pytest.raises(ValueError):
        top_words("a b", n)
