from shop.models import LineItem
from shop.pricing import line_total


def order_total(items: list[LineItem]) -> float:
    total = 0.0
    for item in items:
        total += line_total(item) * (1 - item.discount)
    return round(total, 2)


def summary(items: list[LineItem]) -> str:
    lines = [f"{i.quantity} x {i.product.name}: £{line_total(i):.2f}" for i in items]
    lines.append(f"Total: £{order_total(items):.2f}")
    return "\n".join(lines)
