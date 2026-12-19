from events.bus import EventBus
from events.plugins import AuditLog


def test_audit_log_records_signup() -> None:
    bus = EventBus()
    log = AuditLog(bus)
    bus.emit("signup", {"user": "ana"})
    assert log.entries == [("signup", "ana")]
