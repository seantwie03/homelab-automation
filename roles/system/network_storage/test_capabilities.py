"""Whether the user can use the NFS shares."""

import socket

import pytest

from capabilities import RoleVars, in_vm, run

NFS_PORT = 2049


def answers(server: str) -> bool:
    try:
        with socket.create_connection((server, NFS_PORT), timeout=5):
            return True
    except OSError:
        return False


def read_and_write(path: str) -> None:
    run(f"ls {path}")
    run(f'set -e; file=$(mktemp {path}/.capability-test.XXXXXX); rm "$file"')


def test_the_user_mounts_uses_and_unmounts_each_share(role_vars: RoleVars) -> None:
    shares = role_vars["nfs_mounts"]
    assert shares
    # A VM cannot reach the real server. vms/stand-ins/nfs-server.sh makes one.
    if in_vm() and not all(answers(share["server"]) for share in shares):
        pytest.skip("this VM has no stand-in NFS server")
    for share in shares:
        path = f"{role_vars['nfs_mount_root']}/{share['local_subdir']}"
        # Leave a share that the user has mounted as it is.
        if run(f"findmnt --noheadings --output FSTYPE --mountpoint {path} || true"):
            read_and_write(path)
            continue
        run(f"mount {path}")
        try:
            assert run(f"findmnt --noheadings --output FSTYPE --mountpoint {path}").startswith(
                "nfs"
            )
            read_and_write(path)
        finally:
            run(f"umount {path}")
