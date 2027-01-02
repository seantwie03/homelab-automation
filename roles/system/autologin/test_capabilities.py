"""Whether the screen shows a session without anyone logging in."""

import json
from pathlib import Path

import pytest

from capabilities import RoleVars, run

# From vms/stand-ins/odroidh3plus.sh.
TURNED_OFF = Path("/etc/systemd/system/getty@tty1.service.d/99-skip-in-vm.conf")


def test_the_user_has_a_session_on_tty1(role_vars: RoleVars) -> None:
    if TURNED_OFF.exists():
        pytest.skip("this VM does not log in on tty1")
    sessions = json.loads(run("loginctl --json=short list-sessions"))
    users = [session["user"] for session in sessions if session["tty"] == "tty1"]
    assert users == [role_vars["user"]]
