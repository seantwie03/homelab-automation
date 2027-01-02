"""Whether the agent user is kept out of what it must not reach.

scripts/check-agent-user.sh checks much more, and takes too long to run every time.
"""

from pathlib import Path

import pytest

from capabilities import REPO, refused

# agent-run starts in the current directory, which must not be the user's home.
ANYWHERE = Path("/")


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        (f"ls {Path.home()}", "Permission denied"),
        ("sudo -n true", "a password is required|not allowed|not in the sudoers"),
        # A write here could change what the nightly run does as root.
        (
            f"bash -c 'file=$(mktemp {REPO}/.git/capability-test.XXXXXX) && rm $file'",
            "Permission denied",
        ),
    ],
    ids=["home", "sudo", "git"],
)
def test_the_agent_user_is_refused(command: str, reason: str) -> None:
    refused(f"agent-run {command}", reason, cwd=ANYWHERE)
