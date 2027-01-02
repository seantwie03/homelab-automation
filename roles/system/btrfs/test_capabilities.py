"""Whether the user's files are protected by snapshots, and can be taken out of one."""

import shlex
from collections.abc import Callable
from pathlib import Path

import pytest

from capabilities import RoleVars, run

# Copies any small file of the user's from the newest snapshot, as README.md describes, and
# compares the two. Reading it also checks it against btrfs's checksums.
RESTORE = """\
set -euo pipefail
snapshot=$(find {directory} -mindepth 1 -maxdepth 1 -name 'home.*' | sort | tail -n 1)
[ -n "$snapshot" ] || {{ echo 'no snapshot of /home in {directory}'; exit 1; }}
file=$(find "$snapshot/{user}" -maxdepth 2 -type f -size +0 -size -1024k -print -quit)
[ -n "$file" ] || {{ echo "no small files of {user} in $snapshot"; exit 1; }}
cp -a "$file" {target}
cmp "$file" {target}
"""


def test_a_file_can_be_restored_from_the_newest_home_snapshot(
    as_root: Callable[[str], str], role_vars: RoleVars, tmp_path: Path
) -> None:
    directory = next(
        volume["snapshot_dir"]
        for volume in role_vars["btrbk_volumes"]
        if "home" in volume["subvolumes"]
    )
    target = tmp_path / "restored"
    try:
        as_root(
            RESTORE.format(
                directory=directory, user=role_vars["user"], target=shlex.quote(str(target))
            )
        )
        assert target.owner() == role_vars["user"]
        assert target.read_bytes()
    finally:
        # It may be private, and pytest keeps the directories of its last runs.
        target.unlink(missing_ok=True)


def test_the_user_can_write_to_each_subvolume(role_vars: RoleVars) -> None:
    if not role_vars["btrfs_subvolumes"]:
        pytest.skip("this host has no such subvolumes")
    for subvolume in role_vars["btrfs_subvolumes"]:
        run(f'set -e; file=$(mktemp {subvolume["path"]}/.capability-test.XXXXXX); rm "$file"')


def test_the_user_can_read_a_system_snapshot() -> None:
    listed = run("snapper --no-headers --csvout -c root list --columns number").split()
    snapshots = [number for number in listed if number != "0"]
    if not snapshots:
        pytest.skip("the first nightly run has not taken a snapshot yet")
    run(f"cat /.snapshots/{snapshots[-1]}/snapshot/etc/fstab")
