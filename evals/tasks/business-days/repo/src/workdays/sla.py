from datetime import date

from workdays.calendar import business_days_between

RESPONSE_DAYS = 3


def is_overdue(opened: date, today: date, holidays: set[date] | None = None) -> bool:
    """A support ticket is overdue after more than 3 business days."""
    return business_days_between(opened, today, holidays) > RESPONSE_DAYS
