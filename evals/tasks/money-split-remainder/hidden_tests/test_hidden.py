import pytest
from money import split


@pytest.mark.parametrize(
    ("amount", "parts", "expected"),
    [
        (100, 3, [34, 33, 33]),
        (101, 4, [26, 25, 25, 25]),
        (90, 3, [30, 30, 30]),
        (2, 5, [1, 1, 0, 0, 0]),
        (-100, 3, [-34, -33, -33]),
        (0, 2, [0, 0]),
    ],
)
def test_split(amount: int, parts: int, expected: list[int]) -> None:
    result = split(amount, parts)
    assert result == expected
    assert sum(result) == amount


@pytest.mark.parametrize("parts", [0, -2])
def test_invalid_parts(parts: int) -> None:
    with pytest.raises(ValueError):
        split(100, parts)
