import time
from collections.abc import Callable


class TokenBucket:
    """Allows bursts of up to `capacity` requests, refilled at `rate` tokens per second."""

    def __init__(
        self, rate: float, capacity: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._start = clock()
        self._tokens: float = capacity

    def allow(self) -> bool:
        elapsed = self._clock() - self._start
        self._tokens = self._tokens + elapsed * self.rate
        if self._tokens >= 0:
            self._tokens -= 1
            return True
        return False
