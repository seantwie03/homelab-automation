"""Tests for the helpers of the capability tests, which themselves are not part of this run."""

import subprocess
import sys
import time
from pathlib import Path

import pytest

from capabilities import (
    RoleVars,
    execute,
    list_host_roles,
    read_role_vars,
    refused,
    run,
    this_playbook,
    user_environment,
)

pytestmark = pytest.mark.real_commands

REPO = Path(__file__).resolve().parents[2]
PLAYBOOK = """\
[{hosts: localhost, vars: {user: sean}, roles: [
    {role: plain},
    {role: games, vars: {user: player}},
]}]
"""


@pytest.fixture
def playbook(tmp_path: Path) -> Path:
    for role in ("plain", "games"):
        for directory in ("defaults", "vars"):
            (tmp_path / role / directory).mkdir(parents=True)
        (tmp_path / role / "defaults/main.yml").write_text(
            "user: nobody\nport: 1\nhome: /home/{{ user }}\npaths:\n  - '{{ home }}/a'\n"
        )
    (tmp_path / "games/vars/main.yml").write_text("port: 2\n")
    path = tmp_path / "host.yml"
    path.write_text(PLAYBOOK)
    return path


def test_variables_have_ansibles_precedence(playbook: Path) -> None:
    plain = read_role_vars(playbook.parent / "plain", playbook)
    games = read_role_vars(playbook.parent / "games", playbook)
    assert (plain["user"], plain["port"]) == ("sean", 1)
    assert (games["user"], games["port"]) == ("player", 2)


@pytest.mark.parametrize("name", ["home", "paths"])
def test_a_value_with_jinja_is_refused(playbook: Path, name: str) -> None:
    role_vars = read_role_vars(playbook.parent / "plain", playbook)
    with pytest.raises(ValueError, match=f"{name} contains Jinja"):
        role_vars[name]


def test_role_vars_can_be_listed() -> None:
    assert dict(RoleVars({"a": 1})) == {"a": 1}
    assert len(RoleVars({"a": 1})) == 1


def test_a_hosts_roles_include_dependencies() -> None:
    roles = list_host_roles(REPO / "odroidh3plus.yml")
    # ansible_pull depends on podman, and no role there needs gaming.
    assert {"ansible_pull", "podman", "retrogaming"} <= roles
    assert "gaming" not in roles


def test_a_missing_playbook_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(pytest.UsageError, match=r"cannot list the roles of .*nothing\.yml"):
        list_host_roles(tmp_path / "nothing.yml")


def test_run_returns_output_and_starts_at_home() -> None:
    assert run("pwd") == f"{Path.home()}\n"


def test_run_fails_with_the_commands_output() -> None:
    with pytest.raises(pytest.fail.Exception, match=r"exit status 3\nwrong"):
        run("echo wrong >&2; exit 3")


def test_a_failure_shows_only_the_end_of_long_output() -> None:
    with pytest.raises(pytest.fail.Exception) as failure:
        run("seq 1000; false")
    assert "... 940 lines left out\n941\n" in str(failure.value)


def test_run_stops_everything_after_its_time_limit() -> None:
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception, match=r"still ran after 0\.3 s\nstarted"):
        run("echo started; sleep 20 & sleep 20", timeout=0.3)
    assert time.monotonic() - started < 10


def test_refused_needs_the_expected_reason() -> None:
    refused("echo Permission denied; false", "Permission denied")
    with pytest.raises(pytest.fail.Exception, match="was not refused"):
        refused("true", "Permission denied")
    with pytest.raises(pytest.fail.Exception, match="failed, but not with"):
        refused("no-such-program", "Permission denied")


def test_commands_do_not_see_pytests_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    own_programs = f"{sys.prefix}/bin"
    monkeypatch.setenv("PATH", f"{own_programs}:/usr/bin")
    monkeypatch.setenv("VIRTUAL_ENV", sys.prefix)
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", sys.prefix)
    monkeypatch.setenv("EDITOR", "nvim")
    environment = user_environment()
    assert environment["PATH"] == "/usr/bin"
    assert environment["EDITOR"] == "nvim"
    assert not {"VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"} & environment.keys()
    assert execute("echo $VIRTUAL_ENV", 5, None) == (0, "\n")


def test_only_the_hosts_roles_are_collected(tmp_path: Path) -> None:
    """Run the real conftest.py on a small repository, with pytest in another process."""
    roles = tmp_path / "roles"
    for role in ("here", "elsewhere"):
        directory = roles / "apps" / role
        (directory / "tasks").mkdir(parents=True)
        (directory / "tasks/main.yml").write_text(
            "- name: a task\n  ansible.builtin.debug:\n    msg: hello\n"
        )
        (directory / "test_capabilities.py").write_text("def test_something() -> None: ...\n")
    for name in ("conftest.py", "capabilities.py"):
        (roles / name).write_text((REPO / "roles" / name).read_text())
    (tmp_path / "ansible.cfg").write_text("[defaults]\nroles_path = roles/apps\n")
    (tmp_path / this_playbook().name).write_text("- hosts: localhost\n  roles:\n    - role: here\n")
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\npythonpath = roles\naddopts = --import-mode=importlib\n"
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "roles"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert "here/test_capabilities.py::test_something PASSED" in result.stdout, result
    assert "1 passed" in result.stdout
    assert "elsewhere" not in result.stdout
