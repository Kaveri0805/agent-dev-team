from datetime import date

from library.loans import borrow
from library.models import Book, Member
from library.notifications import reminder

BOOK = Book("978-0", "Dune", "Frank Herbert")
ANA = Member(1, "Ana")


def test_borrow_sets_due_date() -> None:
    loan = borrow(BOOK, ANA, date(2026, 3, 1))
    assert loan.due == date(2026, 3, 15)


def test_reminder() -> None:
    loan = borrow(BOOK, ANA, date(2026, 3, 1))
    assert reminder(loan, date(2026, 3, 14)) == "'Dune' is due in 1 day(s)."
    assert reminder(loan, date(2026, 3, 1)) is None
