"""JSON logging and run-level cost and time tracking."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from agent_team.models import Budget, Event, RunRecord, Usage


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            data.update(extra)
        return json.dumps(data, default=str)


def configure_logging(level: str = "INFO", json_output: bool = True) -> None:
    handler = logging.StreamHandler()
    if json_output:
        handler.setFormatter(JsonFormatter())
    root = logging.getLogger("agent_team")
    root.handlers = [handler]
    root.setLevel(level)


log = logging.getLogger("agent_team")


class BudgetExceededError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Tracker:
    """Adds every model call's usage to the run and enforces the budget."""

    def __init__(self, record: RunRecord, budget: Budget) -> None:
        self.record = record
        self.budget = budget
        self.started = time.monotonic()

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def check(self) -> None:
        if self.record.usage.cost_usd >= self.budget.max_cost_usd:
            raise BudgetExceededError("cost")
        if self.elapsed >= self.budget.max_seconds:
            raise BudgetExceededError("time")

    def add_usage(self, agent: str, usage: Usage) -> None:
        self.record.usage.add(usage)
        self.event(agent, "llm_call", tokens=usage.total_tokens, cost_usd=round(usage.cost_usd, 5))

    def event(self, agent: str, kind: str, **detail: Any) -> None:
        self.record.events.append(Event(agent=agent, kind=kind, detail=detail))
        log.info(kind, extra={"fields": {"agent": agent, **detail}})
