"""Whether the user can start Claude Code."""

import pytest

from capabilities import run


@pytest.mark.parametrize("program", ["claude", "claude-agent-acp"])
def test_it_starts(program: str) -> None:
    run(f"{program} --version")
