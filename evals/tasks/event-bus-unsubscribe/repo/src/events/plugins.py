from typing import Any

from events.bus import EventBus


class OneShotWelcome:
    """Sends a welcome message for the first signup only, then unsubscribes itself."""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.sent: list[str] = []
        bus.subscribe("signup", self.handle)

    def handle(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload["user"])
        self.bus.unsubscribe("signup", self.handle)


class AuditLog:
    """Records every signup."""

    def __init__(self, bus: EventBus) -> None:
        self.entries: list[tuple[str, str]] = []
        bus.subscribe("signup", self.handle)

    def handle(self, payload: dict[str, Any]) -> None:
        self.entries.append(("signup", payload["user"]))
