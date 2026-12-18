"""Split an amount of money, in cents, into parts."""


def split(amount_cents: int, parts: int) -> list[int]:
    if parts < 1:
        raise ValueError("parts must be at least 1")
    sign = -1 if amount_cents < 0 else 1
    share, remainder = divmod(abs(amount_cents), parts)
    return [sign * (share + (1 if i < remainder else 0)) for i in range(parts)]
