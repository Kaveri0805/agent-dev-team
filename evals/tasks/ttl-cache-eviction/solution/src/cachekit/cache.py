import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any


class TTLCache:
    """A size-limited LRU cache whose entries expire `ttl` seconds after they are set."""

    def __init__(
        self, maxsize: int, ttl: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data: OrderedDict[Any, tuple[Any, float]] = OrderedDict()

    def _purge(self) -> None:
        now = self._clock()
        for key in [k for k, (_, expires_at) in self._data.items() if now >= expires_at]:
            del self._data[key]

    def set(self, key: Any, value: Any) -> None:
        self._purge()
        if key in self._data:
            self._data.move_to_end(key)
        elif len(self._data) >= self.maxsize:
            self._data.popitem(last=False)
        self._data[key] = (value, self._clock() + self.ttl)

    def get(self, key: Any, default: Any = None) -> Any:
        self._purge()
        if key not in self._data:
            return default
        self._data.move_to_end(key)
        return self._data[key][0]

    def __len__(self) -> int:
        self._purge()
        return len(self._data)

    def __contains__(self, key: Any) -> bool:
        self._purge()
        return key in self._data
