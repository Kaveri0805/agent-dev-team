"""The working copy of the target repo that agents read and edit."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from agent_team.models import TestReport
from agent_team.sandbox import Sandbox

IGNORED_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
}
GIT_ENV = {
    "GIT_AUTHOR_NAME": "agent-team",
    "GIT_AUTHOR_EMAIL": "agent-team@users.noreply.github.com",
    "GIT_COMMITTER_NAME": "agent-team",
    "GIT_COMMITTER_EMAIL": "agent-team@users.noreply.github.com",
}


# Default lint step: every Python file must parse. Writes nothing, so it works in a
# read-only container. Swap in `ruff check .` for repos that use ruff.
SYNTAX_CHECK = (
    "import ast, pathlib\n"
    "for p in pathlib.Path('.').rglob('*.py'):\n"
    "    if '.git' not in p.parts:\n"
    "        ast.parse(p.read_text(encoding='utf-8'), str(p))\n"
)


class PathOutsideWorkspaceError(ValueError):
    pass


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **GIT_ENV},
    )
    return proc.stdout


class Workspace:
    def __init__(
        self,
        root: Path,
        sandbox: Sandbox,
        test_command: list[str] | None = None,
        lint_command: list[str] | None = None,
        test_timeout: float = 120,
    ) -> None:
        self.root = root.resolve()
        self.sandbox = sandbox
        self.test_command = test_command or [
            "python",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
        ]
        self.lint_command = lint_command or ["python", "-c", SYNTAX_CHECK]
        self.test_timeout = test_timeout

    @classmethod
    def copy_of(cls, source: Path, sandbox: Sandbox, **kwargs: object) -> Workspace:
        """Copy `source` to a temp dir and record a git baseline to diff against."""
        target = Path(tempfile.mkdtemp(prefix="agent-team-")) / source.name
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
        ws = cls(target, sandbox, **kwargs)  # type: ignore[arg-type]
        ws.init_baseline()
        return ws

    # ---- paths -----------------------------------------------------------------
    def resolve(self, rel_path: str) -> Path:
        path = (self.root / rel_path).resolve()
        if path != self.root and self.root not in path.parents:
            raise PathOutsideWorkspaceError(f"{rel_path} is outside the repository")
        return path

    def iter_files(self) -> list[Path]:
        files: list[Path] = []
        for path in sorted(self.root.rglob("*")):
            rel = path.relative_to(self.root)
            if any(part in IGNORED_DIRS for part in rel.parts) or not path.is_file():
                continue
            files.append(path)
        return files

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    # ---- git -------------------------------------------------------------------
    def init_baseline(self) -> None:
        """Make a fresh git repo with one commit, unless this is already a clone."""
        fresh = not (self.root / ".git").exists()
        if fresh:
            _git(self.root, "init", "-q", "-b", "main")
        self._exclude_build_files()
        if fresh:
            _git(self.root, "add", "-A")
            _git(self.root, "commit", "-q", "--allow-empty", "-m", "baseline")

    def _exclude_build_files(self) -> None:
        """Keep caches out of diffs without touching the repo's own .gitignore."""
        exclude = self.root / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as fh:
            fh.write("\n__pycache__/\n*.pyc\n.pytest_cache/\n_hidden_tests/\n")

    def git(self, *args: str) -> str:
        return _git(self.root, *args)

    def diff(self) -> str:
        _git(self.root, "add", "-A")
        return _git(self.root, "diff", "--cached", "HEAD")

    def changed_files(self) -> list[str]:
        _git(self.root, "add", "-A")
        out = _git(self.root, "diff", "--cached", "--name-only", "HEAD")
        return [line for line in out.splitlines() if line]

    def commit(self, message: str) -> None:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", message)

    # ---- checks ----------------------------------------------------------------
    def run_checks(self) -> TestReport:
        tests = self.sandbox.run(self.root, self.test_command, timeout=self.test_timeout)
        lint = self.sandbox.run(self.root, self.lint_command, timeout=self.test_timeout)
        return TestReport(
            passed=tests.exit_code == 0 and lint.exit_code == 0,
            exit_code=tests.exit_code,
            output=tests.output,
            lint_passed=lint.exit_code == 0,
            lint_output=lint.output,
        )
