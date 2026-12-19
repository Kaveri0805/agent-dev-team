from throttle.bucket import TokenBucket


class Throttle:
    """One bucket per client id."""

    def __init__(self, rate: float, capacity: int) -> None:
        self.rate = rate
        self.capacity = capacity
        self._buckets: dict[str, TokenBucket] = {}

    def check(self, client_id: str) -> bool:
        bucket = self._buckets.setdefault(client_id, TokenBucket(self.rate, self.capacity))
        return bucket.allow()
