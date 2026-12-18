from __future__ import annotations

import pytest
from typer.testing import CliRunner

from agent_team.cli import app

from .conftest import ROOT

runner = CliRunner()


@pytest.fixture(autouse=True)
def _in_repo_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)


def test_demo_runs_offline() -> None:
    result = runner.invoke(app, ["demo"])
    assert result.exit_code == 0, result.output
    assert "status:       solved" in result.output
    assert "hidden tests: PASS" in result.output


def test_validate_tasks() -> None:
    result = runner.invoke(app, ["validate-tasks"])
    assert result.exit_code == 0, result.output
    assert "BAD" not in result.output


def test_solve_needs_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    repo = ROOT / "evals/tasks/textstats-word-count/repo"
    issue = ROOT / "evals/tasks/textstats-word-count/task.json"
    result = runner.invoke(app, ["solve", "--repo", str(repo), "--issue", str(issue)])
    assert result.exit_code != 0
    assert "ANTHROPIC_API_KEY" in result.output
