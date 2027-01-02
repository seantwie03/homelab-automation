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
# Of a failed command. Programs put the reason at the end.
MAX_OUTPUT_LINES = 60
# What "uv run" and h set for pytest, and the user's own shell does not have.
OWN_VARIABLES = re.compile(r"VIRTUAL_ENV|(UV|PYTHON|PYTEST)[A-Z_]*")


def this_playbook() -> Path:
    """Return this host's playbook."""
    return REPO / f"{os.uname().nodename.split('.')[0]}.yml"


def list_host_roles(playbook: Path) -> set[str]:
    """Return the roles that a playbook runs, including dependencies.

    Not from ansible-playbook --list-tasks, which does not name a role whose tasks
    only include another one, such as nodejs.
    """
    if not playbook.is_file():
        raise pytest.UsageError(f"this host has no playbook {playbook}")
    roles: set[str] = set()
    waiting = list(read_yaml(playbook)[0]["roles"])
    while waiting:
        entry = waiting.pop()
        name = entry if isinstance(entry, str) else entry["role"]
        if name in roles:
            continue
        directories = list(playbook.parent.glob(f"roles/*/{name}"))
        if len(directories) != 1:
            raise pytest.UsageError(f"{playbook} needs the role {name}, which is not in roles/")
        roles.add(name)
        meta = read_yaml(directories[0] / "meta/main.yml") or {}
        waiting += meta.get("dependencies") or []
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

    def unresolved(self, name: str) -> Any:  # noqa: ANN401 - whatever the YAML has
        """Return a value that contains Jinja, for a test that uses only its other parts."""
        return self._values[name]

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


def execute(
    command: str, timeout: float, cwd: Path | None, *, as_root: bool = False
) -> tuple[int, str]:
    """Run a shell command, and return its exit status and all output."""
    arguments = ["bash", "-c", command]
    if as_root:
        # Only root can stop root's processes, so timeout does it. The limit below
        # comes later, and is for a sudo that hangs.
        arguments = [
            "sudo",
            "-n",
            "timeout",
            "--verbose",
            "--signal=KILL",
            str(timeout),
            *arguments,
        ]
        timeout += 5
    with subprocess.Popen(
        arguments,
        cwd=cwd or Path.home(),
        env=user_environment(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        # sudo remembers the password for one terminal and session.
        start_new_session=not as_root,
    ) as process:
        timed_out = False
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            # Also what the command started, which would keep the pipe open.
            if as_root:
                fail(command, f"sudo still ran after {timeout:g} s", "")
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


def run_as_root(command: str, *, timeout: float = 30) -> str:
    """Run a shell command as root, and return its output. Tests get it from a fixture."""
    status, output = execute(command, timeout, Path("/"), as_root=True)
    if status != 0:
        fail(f"sudo {command}", f"exit status {status}", output)
    return output


def authenticate_sudo() -> str | None:
    """Let sudo ask for the password if it has to. Return why root cannot be used, if so."""
    quiet = subprocess.run(["sudo", "-n", "true"], check=False, capture_output=True)
    if quiet.returncode == 0:
        return None
    try:
        # sudo asks there, whatever the standard streams are.
        with Path("/dev/tty").open("rb"):
            pass
    except OSError:
        return "needs root, and there is no terminal to ask for the password"
    prompt = "[sudo] password for %p, for the tests that need root: "
    asked = subprocess.run(["sudo", "--validate", f"--prompt={prompt}"], check=False)
    return None if asked.returncode == 0 else "needs root, and sudo refused it"


def in_vm() -> bool:
    """Whether this is a test VM and not the real host."""
    detected = subprocess.run(["systemd-detect-virt", "--quiet", "--vm"], check=False)
    return detected.returncode == 0
