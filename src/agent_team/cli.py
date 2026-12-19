"""Command line interface: `agent-team --help`."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated

import typer

from agent_team.llm.base import LLMClient
from agent_team.models import Budget, Issue, Mode, RunRecord
from agent_team.orchestrator import Orchestrator
from agent_team.sandbox import default_sandbox
from agent_team.storage import Store
from agent_team.telemetry import configure_logging
from agent_team.tools import Workspace

app = typer.Typer(add_completion=False, help="A multi-agent team that resolves issues.")

DB = Path(os.environ.get("AGENT_TEAM_DB", ".agent-team/runs.db"))
TASKS = Path("evals/tasks")

ModeOpt = Annotated[Mode, typer.Option(help="team, no-reviewer, or single (baseline).")]
SandboxOpt = Annotated[str, typer.Option(help="docker, local, or auto.")]
ModelOpt = Annotated[str, typer.Option(help="Claude model name.")]


def _llm(model: str) -> LLMClient:
    from agent_team.llm.anthropic_client import AnthropicClient

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise typer.BadParameter("set ANTHROPIC_API_KEY (or try `agent-team demo`)")
    return AnthropicClient(model=model)


def _print_record(record: RunRecord) -> None:
    typer.echo("")
    typer.echo(
        f"status:       {record.status.value}" + (f" ({record.failure})" if record.failure else "")
    )
    typer.echo(f"test loops:   {record.test_loops}   review loops: {record.review_loops}")
    typer.echo(f"tokens:       {record.usage.total_tokens}   cost: ${record.usage.cost_usd:.4f}")
    typer.echo(f"time:         {record.seconds:.1f}s")
    if record.diff:
        typer.echo("\n--- diff ---\n" + record.diff)


@app.command()
def demo(
    sandbox: SandboxOpt = "local",
    verbose: Annotated[bool, typer.Option(help="Print JSON logs.")] = False,
) -> None:
    """Run the full team on a benchmark task with a scripted model. No API key needed."""
    from agent_team.demo import word_count_script
    from agent_team.evaluation import load_tasks, run_hidden_tests

    configure_logging("INFO" if verbose else "WARNING")
    task = load_tasks(TASKS, only=["textstats-word-count"])[0]
    ws = Workspace.copy_of(task.repo, default_sandbox(sandbox))
    record = Orchestrator(word_count_script(), ws).run(task.issue)
    for event in record.events:
        if event.kind in {"agent_start", "checks", "tool_call"}:
            extra = ", ".join(f"{k}={v}" for k, v in event.detail.items())
            typer.echo(f"[{event.agent:>12}] {event.kind} {extra}")
    _print_record(record)
    typer.echo("(token and cost numbers are simulated in the scripted demo)")
    hidden = run_hidden_tests(ws, task)
    typer.echo(f"hidden tests: {'PASS' if hidden.exit_code == 0 else 'FAIL'}")


@app.command()
def solve(
    repo: Annotated[Path, typer.Option(exists=True, file_okay=False, help="Repo to work on.")],
    issue: Annotated[Path, typer.Option(exists=True, help="JSON or markdown issue file.")],
    mode: ModeOpt = Mode.TEAM,
    model: ModelOpt = "claude-sonnet-5-5",
    sandbox: SandboxOpt = "auto",
    max_cost: Annotated[float, typer.Option(help="USD limit for the run.")] = 1.0,
) -> None:
    """Solve an issue in a local repo. Works on a copy; your repo is never changed."""
    configure_logging()
    text = issue.read_text(encoding="utf-8")
    if issue.suffix == ".json":
        data = json.loads(text)
        parsed = Issue.model_validate(data.get("issue", data))  # also accepts a benchmark task.json
    else:
        title, _, body = text.partition("\n")
        parsed = Issue(title=title.lstrip("# ").strip(), body=body.strip())
    ws = Workspace.copy_of(repo, default_sandbox(sandbox))
    record = Orchestrator(_llm(model), ws, mode=mode, budget=Budget(max_cost_usd=max_cost)).run(
        parsed
    )
    Store(DB).save(record)
    _print_record(record)
    typer.echo(f"\nworking copy: {ws.root}")


@app.command("solve-github")
def solve_github(
    issue_url: str,
    mode: ModeOpt = Mode.TEAM,
    model: ModelOpt = "claude-sonnet-5-5",
    sandbox: SandboxOpt = "auto",
    max_cost: float = 1.0,
    open_pr: Annotated[bool, typer.Option(help="Push a branch and open the PR.")] = True,
) -> None:
    """Solve a GitHub issue and open a pull request (draft if it did not pass)."""
    from agent_team.github.flow import solve_issue

    configure_logging()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise typer.BadParameter("set GITHUB_TOKEN")
    result = solve_issue(
        issue_url,
        llm=_llm(model),
        sandbox=default_sandbox(sandbox),
        token=token,
        mode=mode,
        budget=Budget(max_cost_usd=max_cost),
        open_pr=open_pr,
    )
    Store(DB).save(result.record)
    _print_record(result.record)
    if result.pr_url:
        typer.echo(f"\n{'draft ' if result.draft else ''}PR: {result.pr_url}")


@app.command("eval")
def run_evaluation(
    modes: Annotated[list[Mode], typer.Option("--mode", help="Repeat to compare modes.")] = [  # noqa: B006
        Mode.SINGLE,
        Mode.NO_REVIEWER,
        Mode.TEAM,
    ],
    task: Annotated[list[str] | None, typer.Option(help="Only these task ids.")] = None,
    repeats: int = 1,
    model: ModelOpt = "claude-sonnet-5-5",
    sandbox: SandboxOpt = "auto",
    max_cost: float = 1.0,
    out: Annotated[Path, typer.Option(help="Markdown report file.")] = Path("evals/results.md"),
) -> None:
    """Run the benchmark and write a results table."""
    from agent_team.evaluation import load_tasks, report_markdown, run_eval

    configure_logging()
    store = Store(DB)
    tasks = load_tasks(TASKS, only=task)
    llm = _llm(model)
    eval_id, _ = run_eval(
        tasks,
        llm_factory=lambda _: llm,
        sandbox=default_sandbox(sandbox),
        store=store,
        modes=modes,
        repeats=repeats,
        budget=Budget(max_cost_usd=max_cost),
    )
    report = report_markdown(store, eval_id)
    out.write_text(report, encoding="utf-8")
    typer.echo(report)


@app.command()
def report(eval_id: Annotated[str | None, typer.Argument()] = None) -> None:
    """Print the results table for an evaluation (default: the latest)."""
    from agent_team.evaluation import report_markdown

    store = Store(DB)
    chosen = eval_id or store.latest_eval_id()
    if chosen is None:
        raise typer.BadParameter("no evaluations stored yet")
    typer.echo(report_markdown(store, chosen))


@app.command("validate-tasks")
def validate_tasks(sandbox: SandboxOpt = "local") -> None:
    """Check every task: hidden tests fail before the fix and pass after it, and the
    repo's own tests pass both before and after."""
    from agent_team.evaluation import load_tasks, validate_task, visible_tests_pass

    bad = 0
    runner = default_sandbox(sandbox)
    for t in load_tasks(TASKS):
        fails_before, passes_after = validate_task(t, runner)
        visible_start, visible_fixed = visible_tests_pass(t, runner)
        problems = [
            name
            for name, good in [
                ("hidden tests pass before fix", fails_before),
                ("hidden tests fail after fix", passes_after),
                ("own tests fail at start", visible_start),
                ("fix breaks own tests", visible_fixed),
            ]
            if not good
        ]
        bad += bool(problems)
        status = "ok " if not problems else "BAD"
        note = f"  <- {', '.join(problems)}" if problems else ""
        typer.echo(f"{status} {t.id:<28} {t.difficulty:<7} {t.kind}{note}")
    raise typer.Exit(code=1 if bad else 0)


if __name__ == "__main__":
    app()
