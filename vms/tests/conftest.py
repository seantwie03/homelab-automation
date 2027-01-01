"""Shared fixtures, and a guard against running real commands."""

import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest
import yaml
from fakes import FakeRunner

from vm_runner import Paths, VmName, VmSession, VmTarget

type MakeSession = Callable[[FakeRunner], VmSession]

PLAY: dict[str, object] = {
    "name": "Configure host",
    "hosts": "localhost",
    "connection": "local",
    "become": True,
    "vars": {"user": "sean"},
    "pre_tasks": [
        {"name": "old file is absent", "ansible.builtin.file": {"path": "/old", "state": "absent"}}
    ],
    "roles": [{"role": "dnf"}, {"role": "games", "vars": {"user": "player"}}, "fonts"],
}

FLEET = """\
[defaults.vars]
fedora_version = 45

[vms.host-vm]
vars = { host_name = "host" }

[vms.other-vm]
vars = { host_name = "other", playbook = "special.yml" }
"""


@pytest.fixture(autouse=True)
def _block_real_commands(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Stop a test from running a real command, unless it is marked with real_commands."""
    if request.node.get_closest_marker("real_commands"):
        return

    def forbidden(*args: object, **kwargs: object) -> object:
        raise RuntimeError(f"a test ran a real command: {args} {kwargs}")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)


@pytest.fixture
def paths(tmp_path: Path) -> Paths:
    """Return a small repository, and empty directories for logs and collections."""
    repo = tmp_path / "repo"
    for role in ("system/core", "system/dnf", "apps/games", "apps/fonts", "apps/extra"):
        (repo / "roles" / role).mkdir(parents=True)
    defaults = repo / "roles/system/ansible_pull/defaults/main.yml"
    defaults.parent.mkdir(parents=True)
    defaults.write_text('ansible_pip_version: "2.22.1"\n', encoding="utf-8")
    (repo / "host.yml").write_text(yaml.safe_dump([PLAY]), encoding="utf-8")
    (repo / "collections").mkdir()
    (repo / "collections/requirements.yml").write_text(
        "collections:\n  - name: ansible.posix\n    version: 2.1.0\n", encoding="utf-8"
    )
    (repo / "vms").mkdir()
    (repo / "vms/kslauncher.toml").write_text(FLEET, encoding="utf-8")
    return Paths(repo=repo, logs=tmp_path / "logs", collections=tmp_path / "collections")


@pytest.fixture
def make_session(paths: Paths) -> MakeSession:
    """Return a function that creates a session with a fake runner."""

    def make(runner: FakeRunner) -> VmSession:
        return VmSession(
            target=VmTarget(name=VmName("host-vm"), host_name="host", playbook="host.yml"),
            paths=paths,
            runner=runner,
            verbose=False,
            now=lambda: datetime(2027, 1, 1, 12, 30, 0),
        )

    return make
