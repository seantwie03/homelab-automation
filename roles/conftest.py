"""Runs the capability tests of this host's roles only. "h test" starts them."""

from pathlib import Path

import pytest

from capabilities import REPO, RoleVars, list_host_roles, read_role_vars, this_playbook

HOST_ROLES = pytest.StashKey[set[str]]()


def pytest_configure(config: pytest.Config) -> None:
    config.stash[HOST_ROLES] = list_host_roles(this_playbook())


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    # roles/CATEGORY/ROLE/...
    parts = collection_path.relative_to(REPO / "roles").parts
    return True if len(parts) > 1 and parts[1] not in config.stash[HOST_ROLES] else None


@pytest.fixture
def role_vars(request: pytest.FixtureRequest) -> RoleVars:
    """Return the variables of the role that the test belongs to."""
    return read_role_vars(request.path.parent, this_playbook())
