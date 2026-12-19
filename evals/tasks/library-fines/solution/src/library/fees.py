from library.models import Loan

DAILY_FINE_PENCE = 25
MAX_FINE_PENCE = 500


def days_late(loan: Loan) -> int:
    assert loan.returned is not None
    return max(0, (loan.returned - loan.due).days)


def overdue_fine(loan: Loan) -> int:
    """Fine in pence for a returned loan."""
    fine = min(days_late(loan) * DAILY_FINE_PENCE, MAX_FINE_PENCE)
    if loan.member.membership.strip().lower() == "student":
        fine //= 2
    return fine
