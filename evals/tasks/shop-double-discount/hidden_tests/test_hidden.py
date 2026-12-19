from shop.models import LineItem, Product
from shop.orders import with_bulk_discount
from shop.pricing import line_total
from shop.report import order_total, summary

MUG = Product("M1", "Mug", 10.0)
PEN = Product("P1", "Pen", 1.5)


def test_discounted_line_counted_once() -> None:
    assert order_total([LineItem(MUG, 2, 0.1)]) == 18.0


def test_total_equals_sum_of_lines() -> None:
    items = [LineItem(MUG, 2, 0.1), LineItem(PEN, 3, 0.25), LineItem(MUG, 1)]
    assert order_total(items) == round(sum(line_total(i) for i in items), 2)


def test_summary_total_line() -> None:
    assert summary([LineItem(MUG, 2, 0.1)]).splitlines()[-1] == "Total: £18.00"


def test_bulk_discount_still_applies() -> None:
    item = with_bulk_discount(LineItem(PEN, 10))
    assert order_total([item]) == 14.25
