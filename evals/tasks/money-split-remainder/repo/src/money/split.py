"""Split an amount of money, in cents, into parts."""


def split(amount_cents: int, parts: int) -> list[int]:
    share = amount_cents // parts
    return [share] * parts
