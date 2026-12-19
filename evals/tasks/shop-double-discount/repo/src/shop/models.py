from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_price: float  # pounds


@dataclass(frozen=True)
class LineItem:
    product: Product
    quantity: int
    discount: float = 0.0  # fraction, e.g. 0.1 for 10% off
