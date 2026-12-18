"""Run commands against the working copy, either in Docker or as a local process.

Docker is the default for real runs: no network, capped CPU and memory, and a
hard timeout, so code written by an agent can never touch the host. The local
runner exists for tests and for machines without Docker.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

MAX_OUTPUT_CHARS = 12_000


class ExecResult(BaseModel):
    exit_code: int
    output: str
    timed_out: bool = False


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    half = MAX_OUTPUT_CHARS // 2
    return f"{text[:half]}\n... [{len(text) - MAX_OUTPUT_CHARS} chars cut] ...\n{text[-half:]}"


def _run(argv: list[str], cwd: Path | None, timeout: float, env: dict[str, str]) -> ExecResult:
    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        partial = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        return ExecResult(
            exit_code=124, output=_truncate(partial + "\n[timed out]"), timed_out=True
        )
    return ExecResult(exit_code=proc.returncode, output=_truncate(proc.stdout + proc.stderr))


class Sandbox(Protocol):
    def run(self, workdir: Path, command: list[str], timeout: float = 120) -> ExecResult: ...


class LocalSandbox:
    """Runs in a subprocess with a minimal environment. Not isolated: use for tests only."""

    def run(self, workdir: Path, command: list[str], timeout: float = 120) -> ExecResult:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(workdir),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(workdir / "src") + os.pathsep + str(workdir),
        }
        return _run(command, workdir, timeout, env)


class DockerSandbox:
    """One throwaway container per command, with the working copy mounted at /work."""

    def __init__(
        self,
        image: str = "agent-team-sandbox:latest",
        cpus: str = "1",
        memory: str = "1g",
        docker_bin: str = "docker",
    ) -> None:
        self.image = image
        self.cpus = cpus
        self.memory = memory
        self.docker_bin = docker_bin

    def command(self, workdir: Path, command: list[str]) -> list[str]:
        return [
            self.docker_bin,
            "run",
            "--rm",
            "--network",
            "none",
            "--cpus",
            self.cpus,
            "--memory",
            self.memory,
            "--pids-limit",
            "256",
            "--security-opt",
            "no-new-privileges",
            "-e",
            "PYTHONPATH=/work/src:/work",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-v",
            f"{workdir.resolve()}:/work",
            "-w",
            "/work",
            self.image,
            *command,
        ]

    def run(self, workdir: Path, command: list[str], timeout: float = 120) -> ExecResult:
        return _run(self.command(workdir, command), None, timeout, dict(os.environ))


def default_sandbox(kind: str = "auto") -> Sandbox:
    """`docker`, `local`, or `auto` (Docker when its daemon answers, else local)."""
    if kind == "local":
        return LocalSandbox()
    if kind == "docker":
        return DockerSandbox()
    if shutil.which("docker"):
        probe = subprocess.run(["docker", "info"], capture_output=True, check=False)
        if probe.returncode == 0:
            return DockerSandbox()
    return LocalSandbox()
