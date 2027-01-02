"""Whether the user's folders are synced."""

import json
import shlex
from typing import Any

import pytest

from capabilities import RoleVars, in_vm, run

# The key goes through a pipe, since every user can see a command's arguments.
API = """
set -o pipefail
syncthing cli config gui apikey get | sed 's/^/X-API-Key: /' |
    curl --silent --show-error --fail --header @- http://127.0.0.1:8384/rest/{path}
"""


def get(path: str) -> Any:  # noqa: ANN401 - whatever the API returns
    return json.loads(run(API.format(path=path)))


def test_each_folder_is_synced_without_errors_or_conflicts(role_vars: RoleVars) -> None:
    configured = {folder["path"].rstrip("/"): folder for folder in get("config/folders")}
    if in_vm() and not configured:
        pytest.skip("this VM is not paired with another device")
    for path in role_vars["syncthing_folders"]:
        assert path in configured, f"{path} is not shared in Syncthing's web interface"
        folder = configured[path]
        assert not folder["paused"], f"{path} is paused"
        status = get(f"db/status?folder={folder['id']}")
        assert not status["error"], f"{path}: {status['error']}"
        assert not status["errors"], f"{path}: {status['errors']} files could not be synced"
        conflicts = run(f"find {shlex.quote(path)} -name '*.sync-conflict-*'")
        assert not conflicts, f"these need merging, as README.md describes:\n{conflicts}"


def test_a_workstation_is_connected_to_the_server() -> None:
    connections = get("system/connections")["connections"]
    if in_vm() and not connections:
        pytest.skip("this VM is not paired with another device")
    # Only the server is paired with more than one device. They may all be off.
    if len(connections) > 1:
        pytest.skip("this is the server")
    assert connections, "not paired with the server"
    assert all(device["connected"] for device in connections.values()), (
        "not connected to the server"
    )
