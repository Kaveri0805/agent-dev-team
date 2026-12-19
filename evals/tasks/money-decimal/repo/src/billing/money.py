from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    amount: float
    currency: str = "GBP"

    def __add__(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("currency mismatch")
        return Money(self.amount + other.amount, self.currency)

    def __str__(self) -> str:
        return f"{self.amount:.2f} {self.currency}"
