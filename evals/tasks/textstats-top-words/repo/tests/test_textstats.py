from textstats import char_count, word_count


def test_word_count() -> None:
    assert word_count("Hello,  world !") == 2


def test_char_count() -> None:
    assert char_count("a b", include_spaces=False) == 2
