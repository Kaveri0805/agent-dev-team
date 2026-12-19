from datetime import date

import pytest
from workdays.calendar import business_days_between
from workdays.sla import is_overdue

FRI = date(2026, 1, 9)
SAT = date(2026, 1, 10)
MON = date(2026, 1, 12)
NEXT_FRI = date(2026, 1, 16)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (MON, MON, 0),
        (FRI, MON, 1),
        (FRI, SAT, 0),
        (MON, NEXT_FRI, 4),
        (FRI, NEXT_FRI, 5),
        (NEXT_FRI, MON, -4),
        (MON, FRI, -1),
        (MON, SAT, -1),
    ],
)
def test_counts(start: date, end: date, expected: int) -> None:
    assert business_days_between(start, end) == expected


def test_holidays_only_count_on_weekdays_in_range() -> None:
    wed = date(2026, 1, 14)
    holidays = {wed, SAT, date(2026, 3, 1)}
    assert business_days_between(MON, NEXT_FRI, holidays) == 3
    assert business_days_between(NEXT_FRI, MON, holidays) == -3


def test_sla_uses_the_fixed_count() -> None:
    assert not is_overdue(FRI, date(2026, 1, 14))  # 3 business days
    assert is_overdue(FRI, date(2026, 1, 15))
