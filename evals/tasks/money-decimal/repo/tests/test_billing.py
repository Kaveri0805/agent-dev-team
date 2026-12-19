from billing.invoice import invoice_total
from billing.money import Money


def test_add_and_str() -> None:
    assert str(Money(5) + Money(3)) == "8.00 GBP"


def test_invoice_total_same_currency() -> None:
    assert invoice_total([Money(5), Money(7)]).amount == 12
