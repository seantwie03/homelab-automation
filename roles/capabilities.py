"""Helpers for the roles' capability tests, which check what the user can do on this host."""

import os
import re
import signal
import subprocess
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, NoReturn, override

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
# A role's task in the output of ansible-playbook --list-tasks, such as
# "      podman : podman package is installed	TAGS: []".
ROLE_TASK = re.compile(r"^\s+([\w.-]+)\s+:\s", re.MULTILINE)
# Of a failed command. Programs put the reason at the end.
MAX_OUTPUT_LINES = 60
# What "uv run" and h set for pytest, and the user's own shell does not have.
OWN_VARIABLES = re.compile(r"VIRTUAL_ENV|(UV|PYTHON|PYTEST)[A-Z_]*")


def this_playbook() -> Path:
    """Return this host's playbook."""
    return REPO / f"{os.uname().nodename.split('.')[0]}.yml"


def list_host_roles(playbook: Path) -> set[str]:
    """Return the roles that a playbook runs, including dependencies."""
    command = ["ansible-playbook", "-i", "localhost,", "--list-tasks", playbook.name]
    listed = subprocess.run(
        command, cwd=playbook.parent, capture_output=True, text=True, check=False
    )
    roles = set(ROLE_TASK.findall(listed.stdout))
    if listed.returncode != 0 or not roles:
        raise pytest.UsageError(f"cannot list the roles of {playbook}:\n{listed.stderr}")
    return roles


# Variables


class RoleVars(Mapping[str, Any]):
    """A role's variables on this host. It does not resolve Jinja, and refuses such values."""

    def __init__(self, values: Mapping[str, object]) -> None:
        self._values = values

    @override
    def __getitem__(self, name: str) -> Any:
        value = self._values[name]
        if "{{" in str(value):
            raise ValueError(f"{name} contains Jinja, which capability tests do not resolve")
        return value

    @override
    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    @override
    def __len__(self) -> int:
        return len(self._values)


def read_yaml(path: Path) -> Any:  # noqa: ANN401 - whatever the YAML has
    """Return a YAML file's content, or None if there is no such file."""
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None


def read_role_vars(role: Path, playbook: Path) -> RoleVars:
    """Combine a role's variables, with those that win in Ansible last."""
    play = read_yaml(playbook)[0]
    beside_role: dict[str, object] = {}
    for entry in play["roles"]:
        if isinstance(entry, dict) and entry.get("role") == role.name:
            beside_role |= entry.get("vars", {})
    return RoleVars(
        (read_yaml(role / "defaults/main.yml") or {})
        | play.get("vars", {})
        | (read_yaml(role / "vars/main.yml") or {})
        | beside_role
    )


# Commands


def user_environment() -> dict[str, str]:
    """Return the environment without what was added to run pytest."""
    own_programs = str(Path(sys.prefix) / "bin")
    environment = {
        name: value for name, value in os.environ.items() if not OWN_VARIABLES.fullmatch(name)
    }
    path = environment.get("PATH", os.defpath).split(os.pathsep)
    environment["PATH"] = os.pathsep.join(entry for entry in path if entry != own_programs)
    return environment


def execute(command: str, timeout: float, cwd: Path | None) -> tuple[int, str]:
    """Run a shell command, and return its exit status and all output."""
    with subprocess.Popen(
        ["bash", "-c", command],
        cwd=cwd or Path.home(),
        env=user_environment(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    ) as process:
        timed_out = False
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            # Also what the command started, which would keep the pipe open.
            os.killpg(process.pid, signal.SIGKILL)
            output, _ = process.communicate()
        if timed_out:
            fail(command, f"still ran after {timeout:g} s", output)
    return process.returncode, output


def fail(command: str, problem: str, output: str) -> NoReturn:
    """Fail the test, with the command and the end of its output."""
    lines = output.splitlines()
    left_out = len(lines) - MAX_OUTPUT_LINES
    if left_out > 0:
        lines = [f"... {left_out} lines left out", *lines[-MAX_OUTPUT_LINES:]]
    pytest.fail("\n".join([f"$ {command}", problem, *lines]), pytrace=False)


def run(command: str, *, timeout: float = 30, cwd: Path | None = None) -> str:
    """Run a shell command in the home directory, and return its output.

    The test fails if the command does, or if it takes longer than timeout seconds.
    """
    status, output = execute(command, timeout, cwd)
    if status != 0:
        fail(command, f"exit status {status}", output)
    return output


def refused(command: str, reason: str, *, timeout: float = 30, cwd: Path | None = None) -> None:
    """Fail the test unless a command fails, and its output matches a regular expression.

    The reason keeps a command that fails for another one, such as a missing
    program, from passing.
    """
    status, output = execute(command, timeout, cwd)
    if status == 0:
        fail(command, "was not refused", output)
    if not re.search(reason, output):
        fail(command, f"failed, but not with {reason!r}", output)


def in_vm() -> bool:
    """Whether this is a test VM and not the real host."""
    detected = subprocess.run(["systemd-detect-virt", "--quiet", "--vm"], check=False)
    return detected.returncode == 0
