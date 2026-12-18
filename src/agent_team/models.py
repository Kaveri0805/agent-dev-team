"""Typed data passed between the agents and stored for every run."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Issue(BaseModel):
    """The work request: a GitHub issue or a local issue file."""

    title: str
    body: str = ""
    url: str | None = None
    number: int | None = None


class Plan(BaseModel):
    """Planner output."""

    summary: str = Field(description="One or two sentences on what will change and why.")
    files_to_change: list[str] = Field(description="Repo-relative paths that will be edited.")
    steps: list[str] = Field(description="Ordered implementation steps.")
    acceptance_criteria: list[str] = Field(
        description="Checkable statements that must be true when the issue is solved."
    )


class DevResult(BaseModel):
    """Developer output."""

    summary: str = Field(description="What was changed.")
    files_changed: list[str] = Field(default_factory=list)


class TesterResult(BaseModel):
    """Tester output. Test results themselves come from actually running the suite."""

    tests_added: list[str] = Field(
        default_factory=list, description="Test files written or edited."
    )
    notes: str = ""


class Review(BaseModel):
    """Reviewer output."""

    approved: bool
    comments: list[str] = Field(
        default_factory=list, description="Concrete changes requested. Empty when approved."
    )


class PRDescription(BaseModel):
    title: str
    body: str


class TestReport(BaseModel):
    """Result of running tests and lint in the sandbox. Produced by code, never by an LLM."""

    passed: bool
    exit_code: int
    output: str
    lint_passed: bool = True
    lint_output: str = ""


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cost_usd += other.cost_usd

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class Budget(BaseModel):
    max_test_loops: int = 3
    max_review_loops: int = 2
    max_cost_usd: float = 1.0
    max_seconds: float = 600.0
    max_agent_steps: int = 25


class Mode(StrEnum):
    """Configurations compared in the evaluation."""

    TEAM = "team"
    NO_REVIEWER = "no-reviewer"
    SINGLE = "single"


class RunStatus(StrEnum):
    SOLVED = "solved"
    FAILED = "failed"
    STOPPED = "stopped"  # a budget or loop limit was hit
    ERROR = "error"


class FailureCategory(StrEnum):
    TESTS_FAILING = "tests_failing"
    REVIEW_REJECTED = "review_rejected"
    BUDGET = "budget"
    TIMEOUT = "timeout"
    AGENT_ERROR = "agent_error"
    NO_CHANGES = "no_changes"


class Event(BaseModel):
    """One step in a run, kept for tracing and debugging."""

    at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    agent: str
    kind: str
    detail: dict[str, Any] = Field(default_factory=dict)


class RunRecord(BaseModel):
    issue: Issue
    mode: Mode
    model: str
    status: RunStatus = RunStatus.ERROR
    failure: FailureCategory | None = None
    plan: Plan | None = None
    diff: str = ""
    test_reports: list[TestReport] = Field(default_factory=list)
    reviews: list[Review] = Field(default_factory=list)
    test_loops: int = 0
    review_loops: int = 0
    usage: Usage = Field(default_factory=Usage)
    seconds: float = 0.0
    events: list[Event] = Field(default_factory=list)
    pr_description: PRDescription | None = None

    @property
    def tests_passed(self) -> bool:
        return bool(self.test_reports) and self.test_reports[-1].passed
