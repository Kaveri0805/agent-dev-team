from datetime import date

from workdays.calendar import is_business_day


def test_is_business_day() -> None:
    assert is_business_day(date(2026, 1, 5))  # Monday
    assert not is_business_day(date(2026, 1, 3))  # Saturday
    assert not is_business_day(date(2026, 1, 5), {date(2026, 1, 5)})
