from __future__ import annotations

from agent_team.demo import FIXED_MODULE, MODULE, word_count_script
from agent_team.llm.base import LLMResponse
from agent_team.llm.fake import ScriptedLLM, text, tool_call
from agent_team.models import Budget, FailureCategory, Issue, Mode, RunStatus, Usage
from agent_team.orchestrator import Orchestrator
from agent_team.tools import Workspace

ISSUE = Issue(title="word_count counts punctuation", body="Words are letters and digits.")
PLAN = tool_call(
    "submit",
    summary="Use a regex",
    files_to_change=[MODULE],
    steps=["edit word_count"],
    acceptance_criteria=["word_count('a, b') == 2"],
)
FAILING_TEST = (
    "from textstats import word_count\n\ndef test_x():\n    assert word_count('a, b !') == 2\n"
)


def fix() -> list[LLMResponse]:
    return [
        tool_call("write_file", path=MODULE, content=FIXED_MODULE),
        tool_call("submit", summary="fixed", files_changed=[MODULE]),
    ]


def wrong_fix() -> list[LLMResponse]:
    return [
        tool_call("replace_in_file", path=MODULE, old='text.split(" ")', new="text.split()"),
        tool_call("submit", summary="tried", files_changed=[MODULE]),
    ]


def writes_tests() -> list[LLMResponse]:
    return [
        tool_call("write_file", path="tests/test_new.py", content=FAILING_TEST),
        tool_call("submit", tests_added=["tests/test_new.py"]),
    ]


def test_demo_script_solves_after_one_test_loop(workspace: Workspace) -> None:
    llm = word_count_script()
    record = Orchestrator(llm, workspace).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    assert record.test_loops == 1
    assert [r.passed for r in record.test_reports] == [False, True]
    assert record.reviews[-1].approved
    assert "_WORD.findall" in record.diff
    assert record.usage.total_tokens > 0
    # the developer's second prompt carried the failing test output
    second_dev_prompt = llm.calls["developer"][3][0].content[0]
    assert "test run failed" in second_dev_prompt.text  # type: ignore[union-attr]


def test_gives_up_after_max_test_loops(workspace: Workspace) -> None:
    llm = ScriptedLLM({"planner": [PLAN], "developer": wrong_fix() * 3, "tester": writes_tests()})
    # after the first edit, the same `old` text is gone: later edits error but still submit
    budget = Budget(max_test_loops=2)
    record = Orchestrator(llm, workspace, budget=budget).run(ISSUE)
    assert record.status is RunStatus.FAILED
    assert record.failure is FailureCategory.TESTS_FAILING
    assert record.test_loops == 2
    assert len(record.test_reports) == 3


def test_reviewer_rejection_sends_work_back(workspace: Workspace) -> None:
    llm = ScriptedLLM(
        {
            "planner": [PLAN],
            "developer": [*fix(), tool_call("submit", summary="addressed review")],
            "tester": writes_tests(),
            "reviewer": [
                tool_call("submit", approved=False, comments=["add a docstring example"]),
                tool_call("submit", approved=True, comments=[]),
            ],
        }
    )
    record = Orchestrator(llm, workspace).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    assert record.review_loops == 1
    assert "add a docstring example" in llm.calls["developer"][-1][0].content[0].text  # type: ignore[union-attr]


def test_review_loop_limit(workspace: Workspace) -> None:
    reject = tool_call("submit", approved=False, comments=["no"])
    llm = ScriptedLLM(
        {
            "planner": [PLAN],
            "developer": [*fix(), tool_call("submit", summary="again")],
            "tester": writes_tests(),
            "reviewer": [reject, reject],
        }
    )
    record = Orchestrator(llm, workspace, budget=Budget(max_review_loops=1)).run(ISSUE)
    assert record.status is RunStatus.FAILED
    assert record.failure is FailureCategory.REVIEW_REJECTED


def test_no_reviewer_mode_skips_review(workspace: Workspace) -> None:
    llm = ScriptedLLM({"planner": [PLAN], "developer": fix(), "tester": writes_tests()})
    record = Orchestrator(llm, workspace, mode=Mode.NO_REVIEWER).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    assert record.reviews == []


def test_single_agent_baseline(workspace: Workspace) -> None:
    llm = ScriptedLLM({"solo": fix()})
    record = Orchestrator(llm, workspace, mode=Mode.SINGLE).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    assert record.plan is None


def test_no_changes_is_a_failure(workspace: Workspace) -> None:
    llm = ScriptedLLM({"planner": [PLAN], "developer": [tool_call("submit", summary="nothing")]})
    record = Orchestrator(llm, workspace).run(ISSUE)
    assert record.status is RunStatus.FAILED
    assert record.failure is FailureCategory.NO_CHANGES


def test_cost_budget_stops_the_run(workspace: Workspace) -> None:
    pricey = Usage(input_tokens=10, output_tokens=10, cost_usd=0.6)
    llm = ScriptedLLM({"planner": [tool_call("repo_map"), PLAN]}, usage_per_call=pricey)
    record = Orchestrator(llm, workspace, budget=Budget(max_cost_usd=1.0)).run(ISSUE)
    assert record.status is RunStatus.STOPPED
    assert record.failure is FailureCategory.BUDGET
    assert record.usage.cost_usd >= 1.0


def test_agent_that_never_submits_is_an_error(workspace: Workspace) -> None:
    llm = ScriptedLLM({"planner": [text("thinking..."), text("still thinking")]})
    record = Orchestrator(llm, workspace, budget=Budget(max_agent_steps=2)).run(ISSUE)
    assert record.status is RunStatus.ERROR
    assert record.failure is FailureCategory.AGENT_ERROR


def test_invalid_submission_is_returned_for_correction(workspace: Workspace) -> None:
    llm = ScriptedLLM(
        {
            "planner": [tool_call("submit", summary="missing fields"), PLAN],
            "developer": fix(),
            "tester": writes_tests(),
            "reviewer": [tool_call("submit", approved=True)],
        }
    )
    record = Orchestrator(llm, workspace).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    retry_turn = llm.calls["planner"][1][-1].content[0]
    assert retry_turn.is_error  # type: ignore[union-attr]


def test_tester_cannot_touch_source(workspace: Workspace) -> None:
    llm = ScriptedLLM(
        {
            "planner": [PLAN],
            "developer": fix(),
            "tester": [
                tool_call("write_file", path=MODULE, content="cheat = True\n"),
                *writes_tests(),
            ],
            "reviewer": [tool_call("submit", approved=True)],
        }
    )
    record = Orchestrator(llm, workspace).run(ISSUE)
    assert record.status is RunStatus.SOLVED
    assert "cheat" not in (workspace.root / MODULE).read_text()
