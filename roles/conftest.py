"""Runs the capability tests of this host's roles only.

"h test" starts them, with Fedora's pytest and not the one in uv.lock. See pytest.ini.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from capabilities import (
    REPO,
    RoleVars,
    authenticate_sudo,
    list_host_roles,
    read_role_vars,
    run_as_root,
    this_playbook,
)

HOST_ROLES = pytest.StashKey[set[str]]()
NO_ROOT = pytest.StashKey[str | None]()


def pytest_configure(config: pytest.Config) -> None:
    config.stash[HOST_ROLES] = list_host_roles(this_playbook())


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    # roles/CATEGORY/ROLE/...
    parts = collection_path.relative_to(REPO / "roles").parts
    return True if len(parts) > 1 and parts[1] not in config.stash[HOST_ROLES] else None


def pytest_collection_finish(session: pytest.Session) -> None:
    # Once, before the first test, and only if a chosen test needs it.
    needed = not session.config.option.collectonly and any(
        "as_root" in getattr(item, "fixturenames", ()) for item in session.items
    )
    session.config.stash[NO_ROOT] = authenticate_sudo() if needed else None


@pytest.fixture
def as_root(request: pytest.FixtureRequest) -> Callable[[str], str]:
    """Return what runs a command as root. Without a password, the test is skipped."""
    reason = request.config.stash[NO_ROOT]
    if reason:
        pytest.skip(reason)
    return run_as_root


@pytest.fixture
def role_vars(request: pytest.FixtureRequest) -> RoleVars:
    """Return the variables of the role that the test belongs to."""
    return read_role_vars(request.path.parent, this_playbook())
