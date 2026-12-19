from shop.models import LineItem, Product
from shop.pricing import line_total
from shop.report import summary

MUG = Product("M1", "Mug", 10.0)


def test_line_total_with_discount() -> None:
    assert line_total(LineItem(MUG, 2, 0.1)) == 18.0


def test_summary_without_discount() -> None:
    assert summary([LineItem(MUG, 1)]).splitlines()[-1] == "Total: £10.00"
