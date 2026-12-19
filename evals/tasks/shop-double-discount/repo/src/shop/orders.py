from shop.models import LineItem

BULK_THRESHOLD = 10
BULK_DISCOUNT = 0.05


def with_bulk_discount(item: LineItem) -> LineItem:
    """Give 5% off lines of 10 or more units that have no other discount."""
    if item.quantity >= BULK_THRESHOLD and item.discount == 0:
        return LineItem(item.product, item.quantity, BULK_DISCOUNT)
    return item
