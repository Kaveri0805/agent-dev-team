from shop.models import LineItem
from shop.pricing import line_total


def order_total(items: list[LineItem]) -> float:
    return round(sum(line_total(item) for item in items), 2)


def summary(items: list[LineItem]) -> str:
    lines = [f"{i.quantity} x {i.product.name}: £{line_total(i):.2f}" for i in items]
    lines.append(f"Total: £{order_total(items):.2f}")
    return "\n".join(lines)
