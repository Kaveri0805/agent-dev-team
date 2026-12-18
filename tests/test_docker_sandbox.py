"""Runs only where Docker is available (CI builds the sandbox image first)."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from agent_team.sandbox import DockerSandbox
from agent_team.tools import Workspace

IMAGE = "agent-team-sandbox:latest"


def _image_available() -> bool:
    if not shutil.which("docker"):
        return False
    probe = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, check=False)
    return probe.returncode == 0


pytestmark = [
    pytest.mark.docker,
    pytest.mark.skipif(not _image_available(), reason="Docker sandbox image not built"),
]


def test_tests_run_inside_the_container(word_count_repo) -> None:  # type: ignore[no-untyped-def]
    ws = Workspace.copy_of(word_count_repo, DockerSandbox(IMAGE))
    assert ws.run_checks().passed


def test_container_has_no_network(word_count_repo) -> None:  # type: ignore[no-untyped-def]
    ws = Workspace.copy_of(word_count_repo, DockerSandbox(IMAGE))
    code = "import urllib.request; urllib.request.urlopen('https://example.com', timeout=3)"
    result = ws.sandbox.run(ws.root, ["python", "-c", code], timeout=30)
    assert result.exit_code != 0
