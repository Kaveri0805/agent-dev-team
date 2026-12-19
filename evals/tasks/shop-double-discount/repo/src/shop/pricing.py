from shop.models import LineItem


def line_total(item: LineItem) -> float:
    """Price for one line after its discount, rounded to pence."""
    gross = item.product.unit_price * item.quantity
    return round(gross * (1 - item.discount), 2)
