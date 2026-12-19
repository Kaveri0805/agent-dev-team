from collections import defaultdict
from collections.abc import Callable
from typing import Any

Handler = Callable[[dict[str, Any]], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: defaultdict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, topic: str, handler: Handler) -> None:
        self._handlers[topic].append(handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        try:
            self._handlers[topic].remove(handler)
        except ValueError:
            pass

    def emit(self, topic: str, payload: dict[str, Any]) -> None:
        errors: list[Exception] = []
        for handler in list(self._handlers[topic]):  # snapshot: changes apply next time
            try:
                handler(payload)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise ExceptionGroup(f"{len(errors)} handler(s) failed for {topic!r}", errors)
