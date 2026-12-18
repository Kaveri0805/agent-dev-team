"""Provider-neutral message types and the LLM client interface.

Agents only depend on this module, so the model provider can be swapped and the
whole pipeline can be tested with a scripted fake client.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from agent_team.models import Usage


class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str


class ToolUseBlock(BaseModel):
    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict[str, Any] = Field(default_factory=dict)


class ToolResultBlock(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: str
    is_error: bool = False


Block = TextBlock | ToolUseBlock | ToolResultBlock


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: list[Block]


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


class LLMResponse(BaseModel):
    content: list[TextBlock | ToolUseBlock]
    usage: Usage = Field(default_factory=Usage)
    stop_reason: str = "end_turn"

    @property
    def tool_calls(self) -> list[ToolUseBlock]:
        return [b for b in self.content if isinstance(b, ToolUseBlock)]

    @property
    def text(self) -> str:
        return "".join(b.text for b in self.content if isinstance(b, TextBlock))


class LLMClient(Protocol):
    """Anything that can answer one turn of a tool-using conversation."""

    model: str

    def complete(
        self, *, agent: str, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> LLMResponse: ...
