"""Benchmark harness.

A task is a folder in `evals/tasks/<id>/`:

    task.json      id, difficulty, kind, and the issue text
    repo/          the starting code the agents work on
    hidden_tests/  tests the agents never see; the task is solved only if these pass
    solution/      a reference fix laid over repo/, used to validate the task itself
"""

from __future__ import annotations

import json
import shutil
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from agent_team.llm.base import LLMClient
from agent_team.models import Budget, Issue, Mode, RunRecord
from agent_team.orchestrator import Orchestrator
from agent_team.sandbox import ExecResult, Sandbox
from agent_team.storage import Store
from agent_team.telemetry import log
from agent_team.tools import Workspace

HIDDEN_DIR = "_hidden_tests"


@dataclass(frozen=True)
class EvalTask:
    id: str
    difficulty: str
    kind: str
    issue: Issue
    path: Path

    @property
    def repo(self) -> Path:
        return self.path / "repo"

    @property
    def hidden_tests(self) -> Path:
        return self.path / "hidden_tests"

    @property
    def solution(self) -> Path:
        return self.path / "solution"


def load_tasks(root: Path, only: Iterable[str] | None = None) -> list[EvalTask]:
    wanted = set(only or [])
    tasks = []
    for task_file in sorted(root.glob("*/task.json")):
        data = json.loads(task_file.read_text(encoding="utf-8"))
        if wanted and data["id"] not in wanted:
            continue
        tasks.append(
            EvalTask(
                id=data["id"],
                difficulty=data.get("difficulty", "unknown"),
                kind=data.get("kind", "unknown"),
                issue=Issue.model_validate(data["issue"]),
                path=task_file.parent,
            )
        )
    return tasks


def run_hidden_tests(ws: Workspace, task: EvalTask) -> ExecResult:
    """Copy the hidden tests in only after the agents are finished, then run just those."""
    target = ws.root / HIDDEN_DIR
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(task.hidden_tests, target)
    try:
        return ws.sandbox.run(
            ws.root, ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", HIDDEN_DIR]
        )
    finally:
        shutil.rmtree(target, ignore_errors=True)


def apply_overlay(ws: Workspace, overlay: Path) -> None:
    for src in overlay.rglob("*"):
        if src.is_file():
            dest = ws.root / src.relative_to(overlay)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)


def validate_task(task: EvalTask, sandbox: Sandbox) -> tuple[bool, bool]:
    """(hidden tests fail on the starting repo, hidden tests pass with the reference fix)."""
    before = Workspace.copy_of(task.repo, sandbox)
    fails_before = run_hidden_tests(before, task).exit_code != 0
    after = Workspace.copy_of(task.repo, sandbox)
    apply_overlay(after, task.solution)
    passes_after = run_hidden_tests(after, task).exit_code == 0
    return fails_before, passes_after


def visible_tests_pass(task: EvalTask, sandbox: Sandbox) -> tuple[bool, bool]:
    """(the repo's own tests pass on the starting code, and still pass with the reference fix).

    Agents must start from a green test suite, and a correct fix must not break it.
    """
    start = Workspace.copy_of(task.repo, sandbox).run_checks().passed
    fixed_ws = Workspace.copy_of(task.repo, sandbox)
    apply_overlay(fixed_ws, task.solution)
    return start, fixed_ws.run_checks().passed


@dataclass(frozen=True)
class TaskResult:
    task_id: str
    mode: Mode
    solved: bool
    record: RunRecord


def run_eval(
    tasks: list[EvalTask],
    *,
    llm_factory: Callable[[EvalTask], LLMClient],
    sandbox: Sandbox,
    store: Store,
    modes: list[Mode],
    repeats: int = 1,
    budget: Budget | None = None,
) -> tuple[str, list[TaskResult]]:
    eval_id = uuid.uuid4().hex[:8]
    results: list[TaskResult] = []
    for mode in modes:
        for task in tasks:
            for attempt in range(repeats):
                ws = Workspace.copy_of(task.repo, sandbox)
                record = Orchestrator(llm_factory(task), ws, mode=mode, budget=budget).run(
                    task.issue
                )
                solved = run_hidden_tests(ws, task).exit_code == 0
                store.save(record, eval_id=eval_id, task_id=task.id, solved=solved)
                results.append(TaskResult(task.id, mode, solved, record))
                log.info(
                    "eval_task",
                    extra={
                        "fields": {
                            "task": task.id,
                            "mode": mode.value,
                            "attempt": attempt + 1,
                            "solved": solved,
                            "cost_usd": round(record.usage.cost_usd, 4),
                        }
                    },
                )
    return eval_id, results


def report_markdown(store: Store, eval_id: str) -> str:
    rows = store.summarize(eval_id)
    lines = [
        f"## Evaluation `{eval_id}`",
        "",
        "| Mode | Model | Runs | Solved | Avg cost | Avg time | Avg retry loops |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    lines += [
        f"| {r.mode} | {r.model} | {r.runs} | {r.solve_rate:.0%} | ${r.avg_cost_usd:.3f} "
        f"| {r.avg_seconds:.1f}s | {r.avg_loops:.1f} |"
        for r in rows
    ]
    failures = store.failures(eval_id)
    if failures:
        lines += [
            "",
            "### Failures by cause",
            "",
            "| Mode | Cause | Count |",
            "| --- | --- | ---: |",
        ]
        lines += [f"| {mode} | {cause} | {count} |" for mode, cause, count in failures]
    return "\n".join(lines) + "\n"
