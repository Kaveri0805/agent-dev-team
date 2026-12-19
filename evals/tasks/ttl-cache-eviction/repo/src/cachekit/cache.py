import time
from collections.abc import Callable
from typing import Any


class TTLCache:
    """A size-limited cache whose entries expire `ttl` seconds after they are set."""

    def __init__(
        self, maxsize: int, ttl: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data: dict[Any, tuple[Any, float]] = {}  # key -> (value, expires_at)

    def set(self, key: Any, value: Any) -> None:
        if len(self._data) >= self.maxsize and key not in self._data:
            newest = list(self._data)[-1]
            del self._data[newest]
        self._data[key] = (value, self._clock() + self.ttl)

    def get(self, key: Any, default: Any = None) -> Any:
        if key not in self._data:
            return default
        value, expires_at = self._data[key]
        if self._clock() > expires_at:
            return default
        return value

    def __len__(self) -> int:
        return len(self._data)

    def __contains__(self, key: Any) -> bool:
        return key in self._data
