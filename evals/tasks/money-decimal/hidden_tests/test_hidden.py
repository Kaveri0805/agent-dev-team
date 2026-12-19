from decimal import Decimal

import pytest
from billing.invoice import invoice_total
from billing.money import Money
from billing.rates import convert


def test_exact_addition() -> None:
    assert Money(0.1) + Money(0.2) == Money(0.3)
    assert Money("0.10").amount == Decimal("0.10")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.125, "0.13"), ("1.005", "1.01"), (2.675, "2.68"), (5, "5.00"), (Decimal("-1.005"), "-1.01")],
)
def test_rounds_half_up_to_pennies(value: object, expected: str) -> None:
    amount = Money(value).amount  # type: ignore[arg-type]
    assert isinstance(amount, Decimal)
    assert amount == Decimal(expected)
    assert str(amount) == expected


def test_convert_is_exact_and_rounded() -> None:
    euros = convert(Money(10), "EUR")
    assert euros == Money("11.70", "EUR")
    assert convert(Money("1.00", "EUR"), "GBP").amount == Decimal("0.86")  # 0.855 -> 0.86


def test_invoice_totals() -> None:
    lines = [Money(0.1), Money(0.2), Money("10", "EUR")]
    assert invoice_total(lines) == Money("8.85")
    assert invoice_total([]) == Money(0, "GBP")


def test_str_format() -> None:
    assert str(Money(5)) == "5.00 GBP"
    assert str(Money("11.7", "EUR")) == "11.70 EUR"
