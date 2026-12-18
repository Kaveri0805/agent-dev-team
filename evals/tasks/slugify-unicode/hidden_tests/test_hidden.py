import pytest
from slugs import slugify


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Café Crème: 100% fresh!", "cafe-creme-100-fresh"),
        ("  Hello   World  ", "hello-world"),
        ("--already--slugged--", "already-slugged"),
        ("Naïve façade", "naive-facade"),
        ("!!!", ""),
        ("", ""),
        ("Ünïcödé 2026", "unicode-2026"),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert slugify(text) == expected


def test_max_length_no_trailing_hyphen() -> None:
    assert slugify("hello wonderful world", max_length=6) == "hello"
    assert slugify("hello wonderful world", max_length=15) == "hello-wonderful"


def test_max_length_longer_than_slug() -> None:
    assert slugify("short", max_length=50) == "short"
