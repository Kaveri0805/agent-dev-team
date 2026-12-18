"""Tools the agents can call. Each tool has a Pydantic input model that doubles as its schema."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, ValidationError

from agent_team.llm.base import ToolSpec
from agent_team.tools.workspace import PathOutsideWorkspaceError, Workspace

MAX_FILE_CHARS = 20_000
MAX_SEARCH_HITS = 50


class ToolError(Exception):
    """An error the model should see and recover from."""


class NoInput(BaseModel):
    pass


class PathInput(BaseModel):
    path: str = Field(description="Repo-relative file path.")


class SearchInput(BaseModel):
    pattern: str = Field(description="Python regular expression.")
    glob: str = Field(default="**/*.py", description="Which files to search.")


class WriteInput(BaseModel):
    path: str = Field(description="Repo-relative file path. Parent folders are created.")
    content: str = Field(description="The complete new file content.")


class ReplaceInput(BaseModel):
    path: str
    old: str = Field(description="Exact text to replace. Must occur exactly once in the file.")
    new: str = Field(description="Replacement text.")


@dataclass
class Context:
    workspace: Workspace
    write_prefixes: tuple[str, ...] | None = None  # None = may write anywhere


def _check_write(ctx: Context, path: str) -> None:
    if ctx.write_prefixes is not None and not path.startswith(ctx.write_prefixes):
        allowed = ", ".join(ctx.write_prefixes)
        raise ToolError(f"this agent may only write under: {allowed}")


def repo_map(ctx: Context, _: NoInput) -> str:
    """List files with, for Python files, their top-level classes and functions."""
    lines: list[str] = []
    for path in ctx.workspace.iter_files():
        rel = ctx.workspace.rel(path)
        lines.append(rel)
        if path.suffix == ".py":
            try:
                source = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for match in re.finditer(r"^(class|def|async def)\s+(\w+)", source, re.MULTILINE):
                lines.append(f"    {match.group(1)} {match.group(2)}")
    return "\n".join(lines) or "(empty repository)"


def read_file(ctx: Context, args: PathInput) -> str:
    path = ctx.workspace.resolve(args.path)
    if not path.is_file():
        raise ToolError(f"no such file: {args.path}")
    text = path.read_text(encoding="utf-8")
    if len(text) > MAX_FILE_CHARS:
        text = text[:MAX_FILE_CHARS] + "\n... [file truncated]"
    numbered = (f"{i:>4}  {line}" for i, line in enumerate(text.splitlines(), start=1))
    return "\n".join(numbered)


def search(ctx: Context, args: SearchInput) -> str:
    try:
        regex = re.compile(args.pattern)
    except re.error as exc:
        raise ToolError(f"bad regular expression: {exc}") from exc
    hits: list[str] = []
    for path in sorted(ctx.workspace.root.glob(args.glob)):
        if not path.is_file() or ".git" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if regex.search(line):
                hits.append(f"{ctx.workspace.rel(path)}:{number}: {line.strip()}")
                if len(hits) >= MAX_SEARCH_HITS:
                    return "\n".join([*hits, "... more matches cut"])
    return "\n".join(hits) or "no matches"


def write_file(ctx: Context, args: WriteInput) -> str:
    _check_write(ctx, args.path)
    path = ctx.workspace.resolve(args.path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(args.content, encoding="utf-8")
    return f"wrote {args.path} ({len(args.content)} chars)"


def replace_in_file(ctx: Context, args: ReplaceInput) -> str:
    _check_write(ctx, args.path)
    path = ctx.workspace.resolve(args.path)
    if not path.is_file():
        raise ToolError(f"no such file: {args.path}")
    text = path.read_text(encoding="utf-8")
    count = text.count(args.old)
    if count != 1:
        raise ToolError(f"`old` must occur exactly once in {args.path}, found {count} times")
    path.write_text(text.replace(args.old, args.new, 1), encoding="utf-8")
    return f"edited {args.path}"


def run_tests(ctx: Context, _: NoInput) -> str:
    report = ctx.workspace.run_checks()
    status = "PASSED" if report.passed else "FAILED"
    lint = "" if report.lint_passed else f"\n\nLint errors:\n{report.lint_output}"
    return f"{status} (exit {report.exit_code})\n{report.output}{lint}"


def git_diff(ctx: Context, _: NoInput) -> str:
    return ctx.workspace.diff() or "(no changes)"


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[Context, BaseModel], str] = field(repr=False)

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.name,
            description=self.description,
            input_schema=self.input_model.model_json_schema(),
        )


def _tool(name: str, description: str, model: type[BaseModel], fn: Callable[..., str]) -> Tool:
    return Tool(name, description, model, fn)


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        _tool(
            "repo_map", "List repository files and their top-level definitions.", NoInput, repo_map
        ),
        _tool("read_file", "Read a file, with line numbers.", PathInput, read_file),
        _tool("search", "Search file contents with a regular expression.", SearchInput, search),
        _tool(
            "write_file", "Create or overwrite a file with full content.", WriteInput, write_file
        ),
        _tool(
            "replace_in_file",
            "Replace one exact, unique snippet in a file. Prefer this for small edits.",
            ReplaceInput,
            replace_in_file,
        ),
        _tool("run_tests", "Run the test suite and lint in the sandbox.", NoInput, run_tests),
        _tool("git_diff", "Show all changes made so far as a unified diff.", NoInput, git_diff),
    ]
}


class ToolBox:
    """The subset of tools one agent may use, bound to a workspace."""

    def __init__(self, names: list[str], context: Context) -> None:
        unknown = set(names) - TOOLS.keys()
        if unknown:
            raise ValueError(f"unknown tools: {sorted(unknown)}")
        self.tools = {n: TOOLS[n] for n in names}
        self.context = context

    def specs(self) -> list[ToolSpec]:
        return [t.spec() for t in self.tools.values()]

    def execute(self, name: str, raw_input: dict[str, object]) -> tuple[str, bool]:
        """Run a tool. Returns (output, is_error); errors go back to the model, not up the stack."""
        tool = self.tools.get(name)
        if tool is None:
            return f"tool '{name}' is not available to this agent", True
        try:
            args = tool.input_model.model_validate(raw_input)
            return tool.handler(self.context, args), False
        except ValidationError as exc:
            return f"invalid input: {exc.errors(include_url=False)}", True
        except (ToolError, PathOutsideWorkspaceError, UnicodeDecodeError) as exc:
            return str(exc), True
