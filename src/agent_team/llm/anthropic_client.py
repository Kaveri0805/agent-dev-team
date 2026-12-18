"""Claude client built on the Anthropic Messages API with tool use."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

from agent_team.llm.base import LLMResponse, Message, TextBlock, ToolSpec, ToolUseBlock
from agent_team.models import Usage

DEFAULT_MODEL = "claude-sonnet-5-5"


@dataclass(frozen=True)
class Price:
    """USD per million tokens. Some models charge more once a prompt passes a size."""

    input: float
    output: float
    long_input: float | None = None
    long_output: float | None = None
    long_after: int = 100_000  # prompt tokens

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        long = self.long_input is not None and tokens_in > self.long_after
        price_in = self.long_input if long and self.long_input is not None else self.input
        price_out = self.long_output if long and self.long_output is not None else self.output
        return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


# From https://platform.claude.com/docs/en/about-claude/pricing (checked December 2026).
# Override with AGENT_TEAM_PRICE_INPUT / AGENT_TEAM_PRICE_OUTPUT if prices change.
PRICES: dict[str, Price] = {
    "claude-haiku-5-5": Price(0.10, 0.50, long_input=0.50, long_output=2.50),
    "claude-sonnet-5-5": Price(2.0, 10.0),
    "claude-opus-5-5": Price(4.0, 20.0),
}


def price_for(model: str) -> Price:
    raw_in = os.environ.get("AGENT_TEAM_PRICE_INPUT")
    raw_out = os.environ.get("AGENT_TEAM_PRICE_OUTPUT")
    if raw_in and raw_out:
        return Price(float(raw_in), float(raw_out))
    if model in PRICES:
        return PRICES[model]
    raise ValueError(
        f"no price for {model}: add it to PRICES or set "
        "AGENT_TEAM_PRICE_INPUT and AGENT_TEAM_PRICE_OUTPUT"
    )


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
        self.price = price_for(model)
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
        cost = self.price.cost(tokens_in, tokens_out)
        return LLMResponse(
            content=blocks,
            usage=Usage(input_tokens=tokens_in, output_tokens=tokens_out, cost_usd=cost),
            stop_reason=str(raw.stop_reason),
        )
