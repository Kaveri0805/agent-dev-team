from __future__ import annotations

import json

import httpx
import pytest

from agent_team.github import GitHubClient, parse_issue_url


def test_parse_issue_url() -> None:
    ref = parse_issue_url("https://github.com/octo-org/my.repo/issues/42/")
    assert (ref.owner, ref.repo, ref.number) == ("octo-org", "my.repo", 42)
    assert ref.clone_url == "https://github.com/octo-org/my.repo.git"


@pytest.mark.parametrize(
    "url", ["https://github.com/a/b/pull/1", "https://gitlab.com/a/b/issues/1", "nope"]
)
def test_rejects_other_urls(url: str) -> None:
    with pytest.raises(ValueError):
        parse_issue_url(url)


def test_client_reads_issue_and_opens_draft_pr() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET" and request.url.path.endswith("/issues/7"):
            return httpx.Response(
                200,
                json={"title": "Bug", "body": None, "html_url": "https://x/7", "number": 7},
            )
        if request.method == "POST" and request.url.path.endswith("/pulls"):
            return httpx.Response(201, json={"html_url": "https://github.com/o/r/pull/8"})
        return httpx.Response(404)

    client = GitHubClient("tok", transport=httpx.MockTransport(handler))
    ref = parse_issue_url("https://github.com/o/r/issues/7")
    issue = client.get_issue(ref)
    assert issue.title == "Bug"
    assert issue.body == ""

    url = client.create_pull_request(
        ref, head="agent-team/issue-7", base="main", title="Fix", body="b", draft=True
    )
    assert url.endswith("/pull/8")
    sent = json.loads(seen[-1].content)
    assert sent["draft"] is True
    assert seen[-1].headers["Authorization"] == "Bearer tok"
