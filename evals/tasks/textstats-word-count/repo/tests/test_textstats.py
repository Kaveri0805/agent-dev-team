from textstats import char_count, word_count


def test_simple_sentence() -> None:
    assert word_count("the quick fox") == 3


def test_char_count() -> None:
    assert char_count("a b") == 3
    assert char_count("a b", include_spaces=False) == 2
