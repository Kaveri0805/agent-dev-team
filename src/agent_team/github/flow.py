"""Issue URL in, pull request out."""

from __future__ import annotations

import base64
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from agent_team.github.client import GitHubClient, IssueRef, parse_issue_url
from agent_team.llm.base import LLMClient
from agent_team.models import Budget, Mode, RunRecord, RunStatus
from agent_team.orchestrator import Orchestrator
from agent_team.sandbox import Sandbox
from agent_team.tools import Workspace


@dataclass
class PRResult:
    record: RunRecord
    pr_url: str | None
    draft: bool


def _auth_header(token: str) -> str:
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return f"http.extraHeader=Authorization: Basic {basic}"


def clone(ref: IssueRef, token: str) -> Path:
    """Clone without writing the token into the remote URL or .git/config."""
    target = Path(tempfile.mkdtemp(prefix="agent-team-gh-")) / ref.repo
    subprocess.run(
        ["git", "-c", _auth_header(token), "clone", "--depth", "1", ref.clone_url, str(target)],
        check=True,
        capture_output=True,
    )
    return target


def solve_issue(
    issue_url: str,
    *,
    llm: LLMClient,
    sandbox: Sandbox,
    token: str,
    mode: Mode = Mode.TEAM,
    budget: Budget | None = None,
    open_pr: bool = True,
) -> PRResult:
    ref = parse_issue_url(issue_url)
    gh = GitHubClient(token)
    issue = gh.get_issue(ref)
    ws = Workspace(clone(ref, token), sandbox)
    branch = f"agent-team/issue-{ref.number}"
    ws.git("checkout", "-q", "-b", branch)

    record = Orchestrator(llm, ws, mode=mode, budget=budget, write_pr=True).run(issue)
    if not record.diff or not open_pr:
        return PRResult(record, None, draft=True)

    solved = record.status is RunStatus.SOLVED
    title = record.pr_description.title if record.pr_description else issue.title
    body = record.pr_description.body if record.pr_description else ""
    body += f"\n\nCloses #{ref.number}\n\n---\nOpened by agent-dev-team ({mode.value} mode, "
    body += f"${record.usage.cost_usd:.2f}, {record.seconds:.0f}s)."
    if not solved:
        body += f"\n\n**Draft:** stopped with `{record.failure}`. Needs a human."

    ws.commit(f"{title}\n\nCloses #{ref.number}")
    subprocess.run(
        ["git", "-c", _auth_header(token), "push", "-q", "origin", branch],
        cwd=ws.root,
        check=True,
        capture_output=True,
    )
    url = gh.create_pull_request(
        ref, head=branch, base=gh.default_branch(ref), title=title, body=body, draft=not solved
    )
    return PRResult(record, url, draft=not solved)
