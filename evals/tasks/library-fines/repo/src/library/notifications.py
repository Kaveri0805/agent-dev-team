from datetime import date

from library.models import Loan


def reminder(loan: Loan, today: date) -> str | None:
    """A reminder for loans due within two days, or already overdue."""
    days_left = (loan.due - today).days
    if days_left < 0:
        return f"'{loan.book.title}' is {-days_left} day(s) overdue."
    if days_left <= 2:
        return f"'{loan.book.title}' is due in {days_left} day(s)."
    return None
