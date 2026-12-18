"""Claude client built on the Anthropic Messages API with tool use."""

from __future__ import annotations

import os
import time
from typing import Any

from agent_team.llm.base import LLMResponse, Message, TextBlock, ToolSpec, ToolUseBlock
from agent_team.models import Usage

DEFAULT_MODEL = "claude-sonnet-5-5"

# USD per million tokens. Check current pricing and override with
# AGENT_TEAM_PRICE_INPUT / AGENT_TEAM_PRICE_OUTPUT when it changes.
DEFAULT_PRICE_INPUT = 3.0
DEFAULT_PRICE_OUTPUT = 15.0


def _price(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return float(raw) if raw else default


class AnthropicClient:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 4096,
        max_retries: int = 3,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.max_tokens = max_tokens
        self.max_retries = max_retries
        self.price_input = _price("AGENT_TEAM_PRICE_INPUT", DEFAULT_PRICE_INPUT)
        self.price_output = _price("AGENT_TEAM_PRICE_OUTPUT", DEFAULT_PRICE_OUTPUT)
        if client is None:
            import anthropic  # imported lazily so tests never need an API key

            client = anthropic.Anthropic()
        self._client: Any = client

    def complete(
        self, *, agent: str, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> LLMResponse:
        payload = [m.model_dump() for m in messages]
        tool_payload = [t.model_dump() for t in tools]
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                raw = self._client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    system=system,
                    messages=payload,
                    tools=tool_payload,
                )
                return self._convert(raw)
            except Exception as exc:  # network or rate-limit errors: back off and retry
                last_error = exc
                time.sleep(2**attempt)
        raise RuntimeError(f"{agent}: model call failed after retries") from last_error

    def _convert(self, raw: Any) -> LLMResponse:
        blocks: list[TextBlock | ToolUseBlock] = []
        for block in raw.content:
            if block.type == "text":
                blocks.append(TextBlock(text=block.text))
            elif block.type == "tool_use":
                blocks.append(ToolUseBlock(id=block.id, name=block.name, input=dict(block.input)))
        tokens_in = int(raw.usage.input_tokens)
        tokens_out = int(raw.usage.output_tokens)
        cost = (tokens_in * self.price_input + tokens_out * self.price_output) / 1_000_000
        return LLMResponse(
            content=blocks,
            usage=Usage(input_tokens=tokens_in, output_tokens=tokens_out, cost_usd=cost),
            stop_reason=str(raw.stop_reason),
        )
