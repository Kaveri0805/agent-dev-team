from billing.money import Money

RATES = {
    ("GBP", "EUR"): 1.17,
    ("EUR", "GBP"): 0.855,
    ("GBP", "USD"): 1.27,
    ("USD", "GBP"): 0.787,
}


def convert(money: Money, to: str) -> Money:
    if money.currency == to:
        return money
    return Money(money.amount * RATES[(money.currency, to)], to)
