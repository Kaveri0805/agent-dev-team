"""The tool-use loop shared by every agent.

An agent works by calling tools until it calls its `submit` tool, whose input
schema is the agent's Pydantic output model. The result is validated, so
downstream code always receives typed data, never free text.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from agent_team.llm.base import (
    Block,
    LLMClient,
    Message,
    TextBlock,
    ToolResultBlock,
    ToolSpec,
)
from agent_team.telemetry import Tracker
from agent_team.tools import Context, ToolBox

OutputT = TypeVar("OutputT", bound=BaseModel)

SUBMIT = "submit"


class AgentError(Exception):
    pass


@dataclass(frozen=True)
class Agent(Generic[OutputT]):
    name: str
    system_prompt: str
    tool_names: tuple[str, ...]
    output_model: type[OutputT]
    write_prefixes: tuple[str, ...] | None = None

    def submit_spec(self) -> ToolSpec:
        return ToolSpec(
            name=SUBMIT,
            description="Finish your work and hand in the result. Call this exactly once, last.",
            input_schema=self.output_model.model_json_schema(),
        )

    def run(
        self,
        *,
        llm: LLMClient,
        context: Context,
        tracker: Tracker,
        task: str,
        max_steps: int,
    ) -> OutputT:
        box = ToolBox(list(self.tool_names), Context(context.workspace, self.write_prefixes))
        tools = [*box.specs(), self.submit_spec()]
        messages = [Message(role="user", content=[TextBlock(text=task)])]
        tracker.event(self.name, "agent_start")

        for _ in range(max_steps):
            tracker.check()
            response = llm.complete(
                agent=self.name, system=self.system_prompt, messages=messages, tools=tools
            )
            tracker.add_usage(self.name, response.usage)
            messages.append(Message(role="assistant", content=list(response.content)))

            if not response.tool_calls:
                messages.append(
                    Message(
                        role="user",
                        content=[TextBlock(text=f"Use a tool, or call `{SUBMIT}` to finish.")],
                    )
                )
                continue

            results: list[Block] = []
            for call in response.tool_calls:
                if call.name == SUBMIT:
                    try:
                        output = self.output_model.model_validate(call.input)
                    except ValidationError as exc:
                        results.append(
                            ToolResultBlock(
                                tool_use_id=call.id,
                                content=f"invalid submission: {exc.errors(include_url=False)}",
                                is_error=True,
                            )
                        )
                        continue
                    tracker.event(self.name, "agent_submit")
                    return output
                content, is_error = box.execute(call.name, call.input)
                tracker.event(self.name, "tool_call", tool=call.name, error=is_error)
                results.append(
                    ToolResultBlock(tool_use_id=call.id, content=content, is_error=is_error)
                )
            messages.append(Message(role="user", content=results))

        raise AgentError(f"{self.name} did not submit within {max_steps} steps")
