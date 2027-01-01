"""Tests for running real commands."""

from pathlib import Path

import pytest

from vm_runner import ExecutionError, MissingPrerequisiteError, SystemRunner

pytestmark = pytest.mark.real_commands


def test_output_is_collected_and_input_sent() -> None:
    assert SystemRunner().run(["cat"], input="text").stdout == "text"


def test_a_command_without_input_does_not_wait_for_it() -> None:
    assert SystemRunner().run(["cat"]).stdout == ""


def test_a_failure_shows_the_commands_error() -> None:
    with pytest.raises(ExecutionError, match=r"exit status 3\n    wrong"):
        SystemRunner().run(["sh", "-c", "echo wrong >&2; exit 3"])
    assert SystemRunner().run(["false"], check=False).returncode == 1


def test_a_missing_program_is_named(tmp_path: Path) -> None:
    with pytest.raises(MissingPrerequisiteError, match="no-such-program"):
        SystemRunner().run(["no-such-program"])
    with pytest.raises(MissingPrerequisiteError, match="no-such-program"):
        SystemRunner().run_logged(["no-such-program"], tmp_path / "log", show=False)


@pytest.mark.parametrize("show", [True, False])
def test_a_log_gets_all_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], show: bool
) -> None:
    log = tmp_path / "vm/run.log"
    command = ["sh", "-c", "echo out; echo err >&2; exit 3"]
    assert SystemRunner(verbose=show).run_logged(command, log, show=show) == 3
    assert log.read_text() == "out\nerr\n"
    printed = capsys.readouterr()
    assert printed.out == ("out\nerr\n" if show else "")
    assert printed.err.startswith("+ sh") is show
