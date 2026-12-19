from datetime import date, timedelta


def is_business_day(day: date, holidays: set[date] | None = None) -> bool:
    return day.weekday() < 5 and day not in (holidays or set())


def business_days_between(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Business days after `start`, up to and including `end`. Negative if end < start."""
    if end < start:
        return -business_days_between(end, start, holidays)
    days = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if is_business_day(current, holidays):
            days += 1
    return days
