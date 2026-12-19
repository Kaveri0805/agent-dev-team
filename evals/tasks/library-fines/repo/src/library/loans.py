from datetime import date, timedelta

from library.fees import overdue_fine
from library.models import Book, Loan, Member

LOAN_DAYS = 14


def borrow(book: Book, member: Member, today: date) -> Loan:
    return Loan(book=book, member=member, borrowed=today, due=today + timedelta(days=LOAN_DAYS))


def return_book(loan: Loan, today: date) -> int:
    """Mark the loan returned and return the fine due, in pence."""
    loan.returned = today
    return overdue_fine(loan)
