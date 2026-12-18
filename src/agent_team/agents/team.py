"""The four agents, their tools, and the prompts the orchestrator sends them."""

from __future__ import annotations

from agent_team.agents.base import Agent
from agent_team.models import DevResult, Issue, Plan, PRDescription, Review, TesterResult

_SHARED = (
    "You are part of a small software team that resolves issues in a Python repository. "
    "Work only through your tools. Keep changes minimal and focused on the issue. "
    "When you are done, call `submit` exactly once."
)

PLANNER = Agent(
    name="planner",
    system_prompt=(
        f"{_SHARED}\n\nYou are the Planner. Explore the repository, find the code the issue "
        "is about, and write a short plan. Do not change any files. Acceptance criteria must be "
        "specific and testable, for example `word_count('a, b') == 2`."
    ),
    tool_names=("repo_map", "read_file", "search"),
    output_model=Plan,
)

DEVELOPER = Agent(
    name="developer",
    system_prompt=(
        f"{_SHARED}\n\nYou are the Developer. Implement the plan in the source code. Read a "
        "file before editing it. Prefer `replace_in_file` for small edits. Do not edit tests "
        "unless the plan says so. You may run the tests to check your work."
    ),
    tool_names=("repo_map", "read_file", "search", "replace_in_file", "write_file", "run_tests"),
    output_model=DevResult,
)

TESTER = Agent(
    name="tester",
    system_prompt=(
        f"{_SHARED}\n\nYou are the Tester. Write pytest tests under `tests/` that check every "
        "acceptance criterion. Do not change source code: if the code is wrong, the tests "
        "should fail and the Developer will fix it. Run the tests before you submit."
    ),
    tool_names=("repo_map", "read_file", "search", "write_file", "replace_in_file", "run_tests"),
    output_model=TesterResult,
    write_prefixes=("tests/",),
)

REVIEWER = Agent(
    name="reviewer",
    system_prompt=(
        f"{_SHARED}\n\nYou are the Reviewer. Read the diff and check it against the plan. "
        "Request changes only for real problems: a criterion not met, a bug, an unrelated or "
        "risky change, or missing tests. Style nitpicks are not a reason to reject."
    ),
    tool_names=("read_file", "git_diff"),
    output_model=Review,
)

PR_WRITER = Agent(
    name="pr_writer",
    system_prompt=(
        "You write pull request descriptions. Read the diff and submit a short title and a "
        "markdown body with a summary, the list of changes, and how it was tested."
    ),
    tool_names=("git_diff",),
    output_model=PRDescription,
)

SOLO = Agent(
    name="solo",
    system_prompt=(
        f"{_SHARED}\n\nYou work alone: understand the issue, change the code, add tests under "
        "`tests/`, and run them before you submit."
    ),
    tool_names=("repo_map", "read_file", "search", "replace_in_file", "write_file", "run_tests"),
    output_model=DevResult,
)


def _issue_text(issue: Issue) -> str:
    return f"# Issue: {issue.title}\n\n{issue.body}".strip()


def _plan_text(plan: Plan) -> str:
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(plan.steps, start=1))
    criteria = "\n".join(f"- {c}" for c in plan.acceptance_criteria)
    files = ", ".join(plan.files_to_change) or "(not specified)"
    return (
        f"## Plan\n{plan.summary}\n\nFiles: {files}\n\n### Steps\n{steps}"
        f"\n\n### Acceptance criteria\n{criteria}"
    )


def planner_task(issue: Issue) -> str:
    return f"{_issue_text(issue)}\n\nExplore the repository and submit a plan."


def developer_task(issue: Issue, plan: Plan, feedback: str | None = None) -> str:
    text = f"{_issue_text(issue)}\n\n{_plan_text(plan)}"
    if feedback:
        text += f"\n\n## Feedback on your previous attempt\n{feedback}\n\nFix these problems."
    return text + "\n\nImplement the plan and submit a summary."


def tester_task(issue: Issue, plan: Plan) -> str:
    return f"{_issue_text(issue)}\n\n{_plan_text(plan)}\n\nWrite tests for the criteria and submit."


def reviewer_task(issue: Issue, plan: Plan) -> str:
    return f"{_issue_text(issue)}\n\n{_plan_text(plan)}\n\nReview the diff and submit your review."


def solo_task(issue: Issue) -> str:
    return f"{_issue_text(issue)}\n\nResolve the issue and submit a summary."


def pr_task(issue: Issue) -> str:
    return f"{_issue_text(issue)}\n\nWrite the pull request description for the diff."
