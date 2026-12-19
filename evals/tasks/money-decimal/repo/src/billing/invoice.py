from billing.money import Money
from billing.rates import convert


def invoice_total(lines: list[Money], currency: str = "GBP") -> Money:
    """Sum of all lines, converted to `currency`."""
    total = Money(0.0, currency)
    for line in lines:
        total = total + convert(line, currency)
    return total
