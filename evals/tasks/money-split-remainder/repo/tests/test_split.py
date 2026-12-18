from money import split


def test_even_split() -> None:
    assert split(90, 3) == [30, 30, 30]
