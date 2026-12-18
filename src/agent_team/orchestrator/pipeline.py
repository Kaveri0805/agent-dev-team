"""The state machine that runs the agents.

Control flow lives here, in plain code, not inside an agent. That keeps runs
predictable, makes every limit explicit, and lets the pipeline be tested with a
scripted model.
"""

from __future__ import annotations

from agent_team.agents import (
    DEVELOPER,
    PLANNER,
    PR_WRITER,
    REVIEWER,
    SOLO,
    TESTER,
    Agent,
    AgentError,
)
from agent_team.agents.base import OutputT
from agent_team.agents.team import (
    developer_task,
    planner_task,
    pr_task,
    reviewer_task,
    solo_task,
    tester_task,
)
from agent_team.llm.base import LLMClient
from agent_team.models import (
    Budget,
    FailureCategory,
    Issue,
    Mode,
    Plan,
    RunRecord,
    RunStatus,
    TestReport,
)
from agent_team.telemetry import BudgetExceededError, Tracker
from agent_team.tools import Context, Workspace

FEEDBACK_CHARS = 4_000


def _test_feedback(report: TestReport) -> str:
    parts = [f"The test run failed (exit {report.exit_code}):\n{report.output[-FEEDBACK_CHARS:]}"]
    if not report.lint_passed:
        parts.append(f"Lint failed:\n{report.lint_output[-FEEDBACK_CHARS:]}")
    return "\n\n".join(parts)


class Orchestrator:
    def __init__(
        self,
        llm: LLMClient,
        workspace: Workspace,
        mode: Mode = Mode.TEAM,
        budget: Budget | None = None,
        write_pr: bool = False,
    ) -> None:
        self.llm = llm
        self.ws = workspace
        self.mode = mode
        self.budget = budget or Budget()
        self.write_pr = write_pr

    def run(self, issue: Issue) -> RunRecord:
        record = RunRecord(issue=issue, mode=self.mode, model=self.llm.model)
        tracker = Tracker(record, self.budget)
        tracker.event("orchestrator", "run_start", mode=self.mode.value)
        try:
            if self.mode is Mode.SINGLE:
                self._run_single(issue, record, tracker)
            else:
                self._run_team(issue, record, tracker)
            if self.write_pr and self.ws.changed_files():
                record.pr_description = PR_WRITER.run(
                    llm=self.llm,
                    context=Context(self.ws),
                    tracker=tracker,
                    task=pr_task(issue),
                    max_steps=self.budget.max_agent_steps,
                )
        except BudgetExceededError as exc:
            record.status = RunStatus.STOPPED
            record.failure = (
                FailureCategory.TIMEOUT if exc.reason == "time" else FailureCategory.BUDGET
            )
            tracker.event("orchestrator", "budget_exceeded", reason=exc.reason)
        except AgentError as exc:
            record.status = RunStatus.ERROR
            record.failure = FailureCategory.AGENT_ERROR
            tracker.event("orchestrator", "agent_error", error=str(exc))
        finally:
            record.diff = self.ws.diff()
            record.seconds = round(tracker.elapsed, 2)
            tracker.event(
                "orchestrator",
                "run_end",
                status=record.status.value,
                cost_usd=round(record.usage.cost_usd, 4),
            )
        return record

    # ---- modes -----------------------------------------------------------------
    def _run_single(self, issue: Issue, record: RunRecord, tracker: Tracker) -> None:
        self._agent(SOLO, solo_task(issue), tracker)
        if not self._has_changes(record):
            return
        report = self._check(record, tracker)
        self._finish(record, solved=report.passed, failure=FailureCategory.TESTS_FAILING)

    def _run_team(self, issue: Issue, record: RunRecord, tracker: Tracker) -> None:
        plan: Plan = self._agent(PLANNER, planner_task(issue), tracker)
        record.plan = plan

        self._agent(DEVELOPER, developer_task(issue, plan), tracker)
        if not self._has_changes(record):
            return
        self._agent(TESTER, tester_task(issue, plan), tracker)

        while True:
            report = self._check(record, tracker)
            if not report.passed:
                if record.test_loops >= self.budget.max_test_loops:
                    self._finish(record, solved=False, failure=FailureCategory.TESTS_FAILING)
                    return
                record.test_loops += 1
                self._agent(DEVELOPER, developer_task(issue, plan, _test_feedback(report)), tracker)
                continue

            if self.mode is Mode.NO_REVIEWER:
                self._finish(record, solved=True)
                return

            review = self._agent(REVIEWER, reviewer_task(issue, plan), tracker)
            record.reviews.append(review)
            if review.approved:
                self._finish(record, solved=True)
                return
            if record.review_loops >= self.budget.max_review_loops:
                self._finish(record, solved=False, failure=FailureCategory.REVIEW_REJECTED)
                return
            record.review_loops += 1
            feedback = "The reviewer requested changes:\n" + "\n".join(
                f"- {c}" for c in review.comments
            )
            self._agent(DEVELOPER, developer_task(issue, plan, feedback), tracker)

    # ---- helpers ---------------------------------------------------------------
    def _agent(self, agent: Agent[OutputT], task: str, tracker: Tracker) -> OutputT:
        return agent.run(
            llm=self.llm,
            context=Context(self.ws),
            tracker=tracker,
            task=task,
            max_steps=self.budget.max_agent_steps,
        )

    def _check(self, record: RunRecord, tracker: Tracker) -> TestReport:
        report = self.ws.run_checks()
        record.test_reports.append(report)
        tracker.event("orchestrator", "checks", passed=report.passed, exit_code=report.exit_code)
        return report

    def _has_changes(self, record: RunRecord) -> bool:
        if self.ws.changed_files():
            return True
        self._finish(record, solved=False, failure=FailureCategory.NO_CHANGES)
        return False

    @staticmethod
    def _finish(record: RunRecord, *, solved: bool, failure: FailureCategory | None = None) -> None:
        record.status = RunStatus.SOLVED if solved else RunStatus.FAILED
        record.failure = None if solved else failure
