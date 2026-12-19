from library.models import Loan

DAILY_FINE_PENCE = 25
MAX_FINE_PENCE = 500
STUDENT_DISCOUNT = 0.5


def days_late(loan: Loan) -> int:
    assert loan.returned is not None
    return (loan.returned - loan.due).days + 1


def overdue_fine(loan: Loan) -> int:
    """Fine in pence for a returned loan."""
    late = days_late(loan)
    if late <= 0:
        return 0
    fine = late * DAILY_FINE_PENCE
    if loan.member.membership == "student":
        fine = int(fine * STUDENT_DISCOUNT)
    return fine
