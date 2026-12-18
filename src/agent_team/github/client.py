"""A small GitHub REST client: read an issue, open a pull request."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import httpx

from agent_team.models import Issue

ISSUE_URL = re.compile(r"https://github\.com/([\w.-]+)/([\w.-]+)/issues/(\d+)")


@dataclass(frozen=True)
class IssueRef:
    owner: str
    repo: str
    number: int

    @property
    def clone_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}.git"


def parse_issue_url(url: str) -> IssueRef:
    match = ISSUE_URL.fullmatch(url.strip().rstrip("/"))
    if not match:
        raise ValueError(f"not a GitHub issue URL: {url}")
    return IssueRef(match.group(1), match.group(2), int(match.group(3)))


class GitHubClient:
    def __init__(
        self,
        token: str,
        base_url: str = "https://api.github.com",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30,
            transport=transport,
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self._http.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    def get_issue(self, ref: IssueRef) -> Issue:
        data = self._request("GET", f"/repos/{ref.owner}/{ref.repo}/issues/{ref.number}")
        return Issue(
            title=data["title"],
            body=data.get("body") or "",
            url=data["html_url"],
            number=data["number"],
        )

    def default_branch(self, ref: IssueRef) -> str:
        return str(self._request("GET", f"/repos/{ref.owner}/{ref.repo}")["default_branch"])

    def create_pull_request(
        self, ref: IssueRef, *, head: str, base: str, title: str, body: str, draft: bool
    ) -> str:
        data = self._request(
            "POST",
            f"/repos/{ref.owner}/{ref.repo}/pulls",
            json={"title": title, "head": head, "base": base, "body": body, "draft": draft},
        )
        return str(data["html_url"])
