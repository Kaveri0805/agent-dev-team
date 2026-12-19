from decimal import Decimal

from billing.money import Money

RATES = {
    ("GBP", "EUR"): Decimal("1.17"),
    ("EUR", "GBP"): Decimal("0.855"),
    ("GBP", "USD"): Decimal("1.27"),
    ("USD", "GBP"): Decimal("0.787"),
}


def convert(money: Money, to: str) -> Money:
    if money.currency == to:
        return money
    return Money(money.amount * RATES[(money.currency, to)], to)
