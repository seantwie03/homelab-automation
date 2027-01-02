"""Whether this server's Samba shares answer, and need a password."""

from capabilities import RoleVars, refused


def test_each_share_refuses_a_user_without_a_password(role_vars: RoleVars) -> None:
    for share in role_vars["smb_shares"]:
        # A share that does not exist gives BAD_NETWORK_NAME.
        refused(f"smbclient //localhost/{share['name']} -N -c ls", "NT_STATUS_ACCESS_DENIED")
