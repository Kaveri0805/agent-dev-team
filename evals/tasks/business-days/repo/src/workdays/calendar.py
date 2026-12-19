from datetime import date, timedelta


def is_business_day(day: date, holidays: set[date] | None = None) -> bool:
    return day.weekday() < 5 and day not in (holidays or set())


def business_days_between(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Number of business days between two dates."""
    holidays = holidays or set()
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)
    return days - len(holidays)
