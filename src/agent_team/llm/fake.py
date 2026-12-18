"""A scripted LLM for tests and the offline demo.

Each agent gets its own queue of responses. This lets the whole pipeline,
including retries and budget limits, run in CI with no API key and no cost.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import Any

from agent_team.llm.base import LLMResponse, Message, TextBlock, ToolSpec, ToolUseBlock
from agent_team.models import Usage

_ids = itertools.count(1)


def tool_call(name: str, **inputs: Any) -> LLMResponse:
    """A response in which the model calls exactly one tool."""
    return LLMResponse(
        content=[ToolUseBlock(id=f"call_{next(_ids)}", name=name, input=inputs)],
        stop_reason="tool_use",
    )


def text(message: str) -> LLMResponse:
    return LLMResponse(content=[TextBlock(text=message)])


class ScriptedLLM:
    def __init__(
        self,
        script: dict[str, list[LLMResponse]],
        model: str = "scripted",
        usage_per_call: Usage | None = None,
    ) -> None:
        self.model = model
        self._queues = {agent: list(responses) for agent, responses in script.items()}
        self._usage = usage_per_call or Usage(input_tokens=1200, output_tokens=300, cost_usd=0.008)
        self.calls: dict[str, list[list[Message]]] = defaultdict(list)

    def complete(
        self, *, agent: str, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> LLMResponse:
        self.calls[agent].append(list(messages))
        queue = self._queues.get(agent)
        if not queue:
            raise RuntimeError(f"ScriptedLLM: no scripted response left for agent '{agent}'")
        response = queue.pop(0).model_copy(deep=True)
        response.usage = self._usage.model_copy()
        return response

    def add(self, agent: str, *responses: LLMResponse) -> None:
        self._queues.setdefault(agent, []).extend(responses)

    def remaining(self, agent: str) -> int:
        return len(self._queues.get(agent, []))
