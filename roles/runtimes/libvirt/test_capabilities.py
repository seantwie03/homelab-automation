"""Whether the user can manage VMs. It needs no VM, since a host may have none."""

from capabilities import RoleVars, run


def test_the_user_can_list_vms_and_use_the_storage_pools(role_vars: RoleVars) -> None:
    pools = [pool["name"] for pool in role_vars["libvirt_pools"]]
    # In one connection, since each takes a while. virsh goes on after an error.
    commands = ["list --all", *(f"vol-list {pool}" for pool in pools)]
    output = run(f"virsh --connect qemu:///system '{'; '.join(commands)}'")
    assert "error:" not in output, output
