from datetime import date, timedelta

import pytest
from library.loans import borrow, return_book
from library.members import MemberRegistry
from library.models import Book

BOOK = Book("978-0", "Dune", "Frank Herbert")
START = date(2026, 3, 1)
DUE = START + timedelta(days=14)


def fine(membership: str, returned: date) -> int:
    member = MemberRegistry().register("Ana", membership)
    return return_book(borrow(BOOK, member, START), returned)


@pytest.mark.parametrize(
    ("returned", "expected"),
    [
        (DUE - timedelta(days=3), 0),
        (DUE, 0),
        (DUE + timedelta(days=1), 25),
        (DUE + timedelta(days=4), 100),
        (DUE + timedelta(days=20), 500),
        (DUE + timedelta(days=90), 500),
    ],
)
def test_standard_fines(returned: date, expected: int) -> None:
    assert fine("standard", returned) == expected


@pytest.mark.parametrize("membership", ["student", "Student", "STUDENT"])
def test_students_pay_half_rounded_down(membership: str) -> None:
    assert fine(membership, DUE + timedelta(days=3)) == 37  # 75p / 2
    assert fine(membership, DUE + timedelta(days=60)) == 250  # half the £5 cap
    assert fine(membership, DUE) == 0
