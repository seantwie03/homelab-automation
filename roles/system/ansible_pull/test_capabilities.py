"""Whether the nightly run can reach the repository."""

from capabilities import RoleVars, run


def test_the_repository_is_readable_without_credentials(role_vars: RoleVars) -> None:
    # root, who runs ansible-pull, has none of the user's Git settings.
    settings = "GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0"
    run(f"{settings} git ls-remote --exit-code {role_vars['homelab_ansible_repo_git']} main")
