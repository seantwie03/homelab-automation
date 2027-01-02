"""Whether this server offers its NFS shares."""

from capabilities import RoleVars, run


def test_each_share_is_offered(role_vars: RoleVars) -> None:
    # The clients' options contain Jinja, but not the paths.
    paths = {export["path"] for export in role_vars.unresolved("nfs_exports")}
    offered = {line.split()[0] for line in run("showmount --no-headers -e localhost").splitlines()}
    assert paths <= offered
