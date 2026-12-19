from typing import Any

import pytest
from events.bus import EventBus
from events.plugins import AuditLog, OneShotWelcome


def test_one_shot_before_audit_log() -> None:
    bus = EventBus()
    welcome = OneShotWelcome(bus)
    log = AuditLog(bus)
    bus.emit("signup", {"user": "ana"})
    bus.emit("signup", {"user": "ben"})
    assert welcome.sent == ["ana"]
    assert log.entries == [("signup", "ana"), ("signup", "ben")]


def test_subscribe_during_emit_applies_next_time() -> None:
    bus = EventBus()
    calls: list[str] = []

    def late(_: dict[str, Any]) -> None:
        calls.append("late")

    def adder(_: dict[str, Any]) -> None:
        calls.append("adder")
        bus.subscribe("t", late)

    bus.subscribe("t", adder)
    bus.emit("t", {})
    assert calls == ["adder"]
    bus.emit("t", {})
    assert calls == ["adder", "adder", "late"]


def test_all_handlers_run_then_errors_raised_together() -> None:
    bus = EventBus()
    calls: list[str] = []

    def bad1(_: dict[str, Any]) -> None:
        raise ValueError("one")

    def good(_: dict[str, Any]) -> None:
        calls.append("good")

    def bad2(_: dict[str, Any]) -> None:
        raise KeyError("two")

    for handler in (bad1, good, bad2):
        bus.subscribe("t", handler)
    with pytest.raises(ExceptionGroup) as info:
        bus.emit("t", {})
    assert calls == ["good"]
    assert sorted(type(e).__name__ for e in info.value.exceptions) == ["KeyError", "ValueError"]


def test_unsubscribe_unknown_is_a_no_op() -> None:
    bus = EventBus()
    bus.unsubscribe("t", lambda _: None)
    bus.emit("t", {})
