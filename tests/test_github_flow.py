"""The issue-to-PR flow, against a local git remote and a mocked GitHub API."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest

from agent_team.demo import word_count_script
from agent_team.github import GitHubClient, flow
from agent_team.github.client import IssueRef
from agent_team.llm.fake import tool_call
from agent_team.sandbox import LocalSandbox


def git(cwd: Path, *args: str) -> str:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t"}
    env |= {"GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin"}
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env
    ).stdout


@pytest.fixture
def remote(tmp_path: Path, word_count_repo: Path) -> Path:
    src = tmp_path / "src"
    shutil.copytree(word_count_repo, src)
    git(src, "init", "-q", "-b", "main")
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "init")
    bare = tmp_path / "origin.git"
    git(tmp_path, "clone", "-q", "--bare", str(src), str(bare))
    return bare


def test_solve_issue_pushes_branch_and_opens_pr(
    remote: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/issues/7"):
            return httpx.Response(
                200,
                json={
                    "title": "word_count counts punctuation",
                    "body": "Words are letters and digits.",
                    "html_url": "https://github.com/o/r/issues/7",
                    "number": 7,
                },
            )
        if request.url.path.endswith("/pulls"):
            return httpx.Response(201, json={"html_url": "https://github.com/o/r/pull/9"})
        return httpx.Response(200, json={"default_branch": "main"})

    def fake_clone(ref: IssueRef, token: str) -> Path:
        target = tmp_path / "work" / ref.repo
        git(tmp_path, "clone", "-q", str(remote), str(target))
        return target

    monkeypatch.setattr(flow, "clone", fake_clone)
    monkeypatch.setattr(
        flow,
        "GitHubClient",
        lambda token: GitHubClient(token, transport=httpx.MockTransport(handler)),
    )

    llm = word_count_script()
    llm.add("pr_writer", tool_call("submit", title="Fix word_count", body="Uses a regex."))

    result = flow.solve_issue(
        "https://github.com/o/r/issues/7", llm=llm, sandbox=LocalSandbox(), token="tok"
    )

    assert result.pr_url == "https://github.com/o/r/pull/9"
    assert result.draft is False
    pr = json.loads(requests[-1].content)
    assert pr["head"] == "agent-team/issue-7"
    assert pr["title"] == "Fix word_count"
    assert "Closes #7" in pr["body"]
    assert pr["draft"] is False
    log = git(remote, "log", "--oneline", "agent-team/issue-7")
    assert "Fix word_count" in log
