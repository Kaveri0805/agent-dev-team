from __future__ import annotations

from pathlib import Path

import pytest

from agent_team.sandbox import LocalSandbox
from agent_team.tools import Workspace

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "evals" / "tasks"


@pytest.fixture
def sandbox() -> LocalSandbox:
    return LocalSandbox()


@pytest.fixture
def word_count_repo() -> Path:
    return TASKS / "textstats-word-count" / "repo"


@pytest.fixture
def workspace(word_count_repo: Path, sandbox: LocalSandbox) -> Workspace:
    return Workspace.copy_of(word_count_repo, sandbox)
