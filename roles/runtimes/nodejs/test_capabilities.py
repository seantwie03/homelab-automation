"""Whether the user can use the JavaScript tools in a login shell."""

import pytest

from capabilities import run


@pytest.mark.parametrize(
    "command", ["node --print 6*7", "bun --print 6*7", "pnpm --silent dlx --help"]
)
def test_it_runs(command: str) -> None:
    run(f"bash -lc '{command}'")
