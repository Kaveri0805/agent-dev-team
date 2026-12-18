from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from agent_team.llm.anthropic_client import AnthropicClient, price_for
from agent_team.llm.base import Message, TextBlock, ToolSpec, ToolUseBlock
from agent_team.llm.fake import ScriptedLLM, tool_call


class FakeMessages:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> SimpleNamespace:
        if self.fail_times:
            self.fail_times -= 1
            raise ConnectionError("flaky")
        self.kwargs = kwargs
        return SimpleNamespace(
            content=[
                SimpleNamespace(type="text", text="Let me look."),
                SimpleNamespace(type="tool_use", id="t1", name="read_file", input={"path": "a"}),
            ],
            usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000),
            stop_reason="tool_use",
        )


def make(messages: FakeMessages, monkeypatch: pytest.MonkeyPatch) -> AnthropicClient:
    monkeypatch.setattr("time.sleep", lambda _: None)
    monkeypatch.setenv("AGENT_TEAM_PRICE_INPUT", "3")
    monkeypatch.setenv("AGENT_TEAM_PRICE_OUTPUT", "15")
    return AnthropicClient(client=SimpleNamespace(messages=messages))


def test_anthropic_client_converts_blocks_and_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeMessages()
    client = make(fake, monkeypatch)
    spec = ToolSpec(name="read_file", description="d", input_schema={"type": "object"})
    response = client.complete(
        agent="planner",
        system="sys",
        messages=[Message(role="user", content=[TextBlock(text="hi")])],
        tools=[spec],
    )
    assert response.text == "Let me look."
    assert response.tool_calls == [ToolUseBlock(id="t1", name="read_file", input={"path": "a"})]
    assert response.usage.cost_usd == pytest.approx(3.0 + 1.5)
    assert fake.kwargs["messages"][0]["content"][0] == {"type": "text", "text": "hi"}
    assert fake.kwargs["tools"][0]["name"] == "read_file"


def test_anthropic_client_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make(FakeMessages(fail_times=2), monkeypatch)
    response = client.complete(agent="a", system="s", messages=[], tools=[])
    assert response.tool_calls


def test_anthropic_client_gives_up(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make(FakeMessages(fail_times=5), monkeypatch)
    with pytest.raises(RuntimeError, match="failed after retries"):
        client.complete(agent="a", system="s", messages=[], tools=[])


def test_scripted_llm_runs_out() -> None:
    llm = ScriptedLLM({"planner": [tool_call("repo_map")]})
    llm.complete(agent="planner", system="", messages=[], tools=[])
    assert llm.remaining("planner") == 0
    with pytest.raises(RuntimeError, match="no scripted response"):
        llm.complete(agent="planner", system="", messages=[], tools=[])


def test_prices_per_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGENT_TEAM_PRICE_INPUT", raising=False)
    monkeypatch.delenv("AGENT_TEAM_PRICE_OUTPUT", raising=False)
    assert price_for("claude-sonnet-5-5").cost(1_000_000, 1_000_000) == pytest.approx(12.0)
    haiku = price_for("claude-haiku-5-5")
    assert haiku.cost(100_000, 10_000) == pytest.approx(0.01 + 0.005)  # normal rate
    assert haiku.cost(200_000, 10_000) == pytest.approx(0.10 + 0.025)  # long-prompt rate
    with pytest.raises(ValueError, match="no price"):
        price_for("some-unknown-model")


def test_price_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_TEAM_PRICE_INPUT", "1")
    monkeypatch.setenv("AGENT_TEAM_PRICE_OUTPUT", "2")
    assert price_for("some-unknown-model").cost(1_000_000, 1_000_000) == pytest.approx(3.0)
