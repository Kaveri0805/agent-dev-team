from __future__ import annotations

from pathlib import Path

from agent_team.sandbox import DockerSandbox
from agent_team.tools import Context, ToolBox, Workspace

MODULE = "src/textstats/__init__.py"
ALL = ["repo_map", "read_file", "search", "write_file", "replace_in_file", "run_tests", "git_diff"]


def box(ws: Workspace, prefixes: tuple[str, ...] | None = None) -> ToolBox:
    return ToolBox(ALL, Context(ws, prefixes))


def test_repo_map_lists_files_and_functions(workspace: Workspace) -> None:
    out, err = box(workspace).execute("repo_map", {})
    assert not err
    assert MODULE in out
    assert "def word_count" in out
    assert ".git" not in out


def test_read_file_numbers_lines(workspace: Workspace) -> None:
    out, err = box(workspace).execute("read_file", {"path": MODULE})
    assert not err
    assert out.splitlines()[0].strip().startswith("1")


def test_paths_cannot_escape_the_repo(workspace: Workspace) -> None:
    out, err = box(workspace).execute("read_file", {"path": "../../etc/passwd"})
    assert err
    assert "outside" in out


def test_replace_requires_a_unique_match(workspace: Workspace) -> None:
    tools = box(workspace)
    out, err = tools.execute("replace_in_file", {"path": MODULE, "old": "text", "new": "x"})
    assert err
    assert "exactly once" in out
    out, err = tools.execute(
        "replace_in_file",
        {"path": MODULE, "old": 'text.split(" ")', "new": "text.split()"},
    )
    assert not err
    assert "text.split()" in (workspace.root / MODULE).read_text()


def test_write_prefix_is_enforced(workspace: Workspace) -> None:
    tools = box(workspace, prefixes=("tests/",))
    out, err = tools.execute("write_file", {"path": MODULE, "content": "x"})
    assert err
    assert "only write under" in out
    _, err = tools.execute("write_file", {"path": "tests/test_new.py", "content": "x = 1\n"})
    assert not err


def test_invalid_input_goes_back_to_the_model(workspace: Workspace) -> None:
    out, err = box(workspace).execute("read_file", {"wrong": 1})
    assert err
    assert "invalid input" in out


def test_unknown_tool(workspace: Workspace) -> None:
    out, err = ToolBox(["read_file"], Context(workspace)).execute("write_file", {})
    assert err
    assert "not available" in out


def test_search_and_diff(workspace: Workspace) -> None:
    tools = box(workspace)
    out, _ = tools.execute("search", {"pattern": r"def \w+_count"})
    assert "word_count" in out
    assert "char_count" in out
    assert tools.execute("git_diff", {})[0] == "(no changes)"
    tools.execute("write_file", {"path": "NOTES.md", "content": "hi\n"})
    assert "NOTES.md" in tools.execute("git_diff", {})[0]


def test_run_tests_reports_pass_and_fail(workspace: Workspace) -> None:
    tools = box(workspace)
    assert tools.execute("run_tests", {})[0].startswith("PASSED")
    tools.execute(
        "write_file", {"path": "tests/test_bad.py", "content": "def test_x():\n    assert False\n"}
    )
    assert tools.execute("run_tests", {})[0].startswith("FAILED")


def test_caches_never_show_up_in_the_diff(workspace: Workspace) -> None:
    workspace.run_checks()
    assert workspace.changed_files() == []


def test_docker_command_is_locked_down(tmp_path: Path) -> None:
    cmd = DockerSandbox(image="img").command(tmp_path, ["python", "-m", "pytest"])
    joined = " ".join(cmd)
    assert "--network none" in joined
    assert "--memory 1g" in joined
    assert "no-new-privileges" in joined
    assert f"{tmp_path.resolve()}:/work" in joined
    assert cmd[-3:] == ["python", "-m", "pytest"]


def test_lint_catches_syntax_errors(workspace: Workspace) -> None:
    (workspace.root / "src" / "broken.py").write_text("def oops(:\n")
    report = workspace.run_checks()
    assert not report.lint_passed
    assert not report.passed
    assert "broken.py" in report.lint_output
