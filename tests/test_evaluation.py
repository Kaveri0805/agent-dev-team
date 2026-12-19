from __future__ import annotations

from pathlib import Path

import pytest

from agent_team.demo import word_count_script
from agent_team.evaluation import (
    load_tasks,
    report_markdown,
    run_eval,
    validate_task,
    visible_tests_pass,
)
from agent_team.llm.fake import ScriptedLLM, tool_call
from agent_team.models import Mode
from agent_team.sandbox import LocalSandbox
from agent_team.storage import Store

from .conftest import TASKS

ALL_TASKS = load_tasks(TASKS)


def test_tasks_load() -> None:
    assert len(ALL_TASKS) >= 16
    assert {t.difficulty for t in ALL_TASKS} >= {"easy", "medium", "hard"}


@pytest.mark.parametrize("task", ALL_TASKS, ids=lambda t: t.id)
def test_every_task_is_valid(task, sandbox: LocalSandbox) -> None:  # type: ignore[no-untyped-def]
    fails_before, passes_after = validate_task(task, sandbox)
    assert fails_before, "hidden tests must fail on the starting repo"
    assert passes_after, "hidden tests must pass with the reference solution"
    visible_start, visible_fixed = visible_tests_pass(task, sandbox)
    assert visible_start, "the repo's own tests must pass before any change"
    assert visible_fixed, "the reference solution must not break the repo's own tests"


def test_eval_scores_with_hidden_tests_and_reports(tmp_path: Path, sandbox: LocalSandbox) -> None:
    tasks = load_tasks(TASKS, only=["textstats-word-count"])
    store = Store(tmp_path / "runs.db")

    def factory(_task: object) -> ScriptedLLM:
        return word_count_script()

    eval_id, results = run_eval(
        tasks, llm_factory=factory, sandbox=sandbox, store=store, modes=[Mode.TEAM], repeats=2
    )
    assert [r.solved for r in results] == [True, True]
    report = report_markdown(store, eval_id)
    assert "| team | scripted-demo | 2 | 100% |" in report
    assert store.latest_eval_id() == eval_id


def test_a_run_that_passes_its_own_tests_can_still_fail_hidden_tests(
    tmp_path: Path, sandbox: LocalSandbox
) -> None:
    """The agents' own tests are not trusted: only hidden tests decide 'solved'."""
    tasks = load_tasks(TASKS, only=["textstats-word-count"])
    weak = ScriptedLLM(
        {
            "solo": [
                tool_call(
                    "replace_in_file",
                    path="src/textstats/__init__.py",
                    old='text.split(" ")',
                    new="text.split()",
                ),
                tool_call("submit", summary="split on whitespace"),
            ]
        }
    )
    store = Store(tmp_path / "runs.db")
    eval_id, results = run_eval(
        tasks, llm_factory=lambda _: weak, sandbox=sandbox, store=store, modes=[Mode.SINGLE]
    )
    assert results[0].record.status.value == "solved"  # its own test suite passed
    assert results[0].solved is False  # ...but the hidden tests did not
    assert "hidden_tests_failed" in report_markdown(store, eval_id)
