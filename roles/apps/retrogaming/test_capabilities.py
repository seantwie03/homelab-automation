"""Whether the games are usable by the account that plays them."""

import shlex
from collections.abc import Callable

from capabilities import RoleVars


def test_the_player_can_use_the_games_and_saves(
    as_root: Callable[[str], str], role_vars: RoleVars
) -> None:
    player = f"runuser -u {role_vars['user']} --"
    for name in ("roms", "bios", "saves", "media"):
        as_root(f"{player} ls {shlex.quote(role_vars[f'emulation_{name}_path'])}")
    saves = shlex.quote(role_vars["emulation_saves_path"])
    as_root(f"{player} test -w {saves} || {{ echo 'cannot write to {saves}'; exit 1; }}")
