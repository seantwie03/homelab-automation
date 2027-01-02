"""Tests for bootstrap, sync, and apply, from the command line down to the commands they run."""

import shlex
from pathlib import Path

import pytest
from fakes import FakeRunner, PlaybookRun, report_line, totals

from conftest import MakeSession
from vm_runner import PARTIAL_PLAYBOOK, Paths, main

CHANGED = PlaybookRun(report=f"{report_line('changed', diff='+new')}\n{totals(1)}")
UNCHANGED = PlaybookRun()
FAILED = PlaybookRun(returncode=2, report=report_line("failed", msg="no such package"))


def run(paths: Paths, runner: FakeRunner, *args: str) -> int:
    return main(args, paths=paths, runner=runner)


def playbook_runs(runner: FakeRunner) -> list[str]:
    return [line for line in runner.lines if "ansible-playbook" in line]


def test_apply_starts_syncs_and_runs_the_hosts_playbook(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner(CHANGED)
    assert run(paths, runner, "apply", "host-vm") == 0
    assert runner.index("start host-vm --wait") < runner.index("setup-ssh host-vm")
    assert runner.index("setup-ssh") < runner.index("host-vm-root:/opt/homelab-automation/")
    assert runner.index("/.git/") < runner.index("ansible-playbook")
    assert playbook_runs(runner)[0].endswith("--diff host.yml")
    assert not any("revert" in line for line in runner.lines)
    printed = capsys.readouterr()
    assert printed.out == "changed: a task\n"
    assert runner.shown == [False]
    (log,) = (paths.logs / "host-vm").iterdir()
    assert str(log) in printed.err


def test_a_second_run_without_changes_passes(paths: Paths) -> None:
    runner = FakeRunner(CHANGED, UNCHANGED)
    assert run(paths, runner, "apply", "host-vm", "--check-idempotence") == 0
    assert len(playbook_runs(runner)) == 2


def test_a_second_run_with_changes_fails_and_shows_them(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner(UNCHANGED, CHANGED)
    assert run(paths, runner, "apply", "host-vm", "--check-idempotence") == 3
    printed = capsys.readouterr()
    assert printed.out == "changed: a task\n    +new\n"
    assert "the second run changed 1 task" in printed.err


def test_a_failed_first_run_stops(paths: Paths, capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(FAILED)
    assert run(paths, runner, "apply", "host-vm", "--check-idempotence") == 3
    assert len(playbook_runs(runner)) == 1
    assert capsys.readouterr().out == "failed: a task\n    no such package\n"


def test_a_failed_second_run_is_reported(paths: Paths, capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(UNCHANGED, FAILED)
    assert run(paths, runner, "apply", "host-vm", "--check-idempotence") == 3
    assert "no such package" in capsys.readouterr().out


def test_a_playbook_that_cannot_start_shows_its_output(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner(PlaybookRun(returncode=4, report="", output="syntax error\n"))
    assert run(paths, runner, "apply", "host-vm") == 3
    assert "    syntax error" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("option", "expected"),
    [
        (["--revert"], "snap revert host-vm --yes"),
        (["--revert", "clean"], "snap revert host-vm --snap clean --yes"),
    ],
)
def test_revert_comes_first(paths: Paths, option: list[str], expected: str) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "apply", "host-vm", *option) == 0
    assert runner.lines[0] == f"kslauncher {expected}"


def test_no_sync_tags_and_playbook(paths: Paths) -> None:
    runner = FakeRunner()
    options = ["--no-sync", "--tags", "a b", "--playbook", "x.yml", "--verbose"]
    assert run(paths, runner, "apply", "host-vm", *options) == 0
    assert not any(line.startswith("rsync") for line in runner.lines)
    assert playbook_runs(runner)[0].endswith("--tags 'a b' x.yml")
    assert runner.shown == [True]


def test_a_role_runs_from_a_partial_playbook(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "apply", "host-vm", "--role", "games") == 0
    written = runner.index(f"cat > /opt/homelab-automation/{PARTIAL_PLAYBOOK}")
    assert "role: games" in (runner.inputs[written] or "")
    # A sync would delete the file.
    assert runner.index("rsync") < written < runner.index("ansible-playbook")
    assert playbook_runs(runner)[0].endswith(PARTIAL_PLAYBOOK)
    assert "Running role games of host.yml" in capsys.readouterr().err


def test_an_unknown_role_is_refused_before_the_vm_is_touched(paths: Paths) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "apply", "host-vm", "--revert", "--role", "nothing") == 1
    assert runner.calls == []


def test_test_syncs_and_runs_h_test_as_the_user(paths: Paths) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "test", "host-vm", "-k", "a or b", "-v") == 0
    assert runner.index("rsync") < runner.index("h test")
    assert runner.index("/etc/sudoers.d/") < runner.index("h test")
    assert runner.calls[-1][:4] == ["ssh", "-o", "BatchMode=yes", "host-vm"]
    login_shell = shlex.split(runner.calls[-1][4])
    assert login_shell[:2] == ["bash", "-lc"]
    assert shlex.split(login_shell[2]) == ["h", "test", "-k", "a or b", "-v"]
    assert playbook_runs(runner) == []
    assert runner.shown == [True]


def test_failed_capability_tests_fail(paths: Paths, capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(PlaybookRun(returncode=1))
    assert run(paths, runner, "test", "host-vm") == 3
    assert "the capability tests failed with exit status 1" in capsys.readouterr().err


def test_failed_units_fail_after_the_tests_ran(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner(failed_units="a.service loaded failed failed A\n")
    assert run(paths, runner, "test", "host-vm") == 3
    assert "h test" in runner.lines[-1]
    assert capsys.readouterr().out == "failed unit: a.service\n"


def test_apply_can_test_afterwards(paths: Paths) -> None:
    runner = FakeRunner(UNCHANGED, UNCHANGED)
    assert run(paths, runner, "apply", "host-vm", "--check-idempotence", "--test") == 0
    assert "h test" in runner.lines[-1]
    runner = FakeRunner(FAILED)
    assert run(paths, runner, "apply", "host-vm", "--test") == 3
    assert not any("h test" in line for line in runner.lines)


def test_sync_runs_no_playbook(paths: Paths) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "sync", "host-vm") == 0
    assert playbook_runs(runner) == []
    assert any("--delete-after" in line for line in runner.lines)


def test_bootstrap_installs_syncs_and_takes_a_snapshot(paths: Paths) -> None:
    runner = FakeRunner()
    assert run(paths, runner, "bootstrap", "host-vm") == 0
    script = runner.lines[runner.index("dnf install")]
    assert "ansible-core~=2.22.1" in script
    assert "ansible-pull.service.d/99-skip-in-vm.conf" in script
    # There are no local collections, and the host has no stand-ins.
    assert runner.index("rsync") < runner.index("ansible-galaxy")
    assert not any("stand-ins" in line for line in runner.lines)
    assert runner.lines[-1] == "kslauncher snap create host-vm --snap bootstrapped --offline"


def test_bootstrap_uses_local_collections_and_stand_ins(paths: Paths) -> None:
    manifest = paths.collections / "ansible/posix/MANIFEST.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"collection_info": {"version": "2.1.0"}}', encoding="utf-8")
    script = paths.vms / "stand-ins/host.sh"
    script.parent.mkdir()
    script.touch()
    runner = FakeRunner()
    assert run(paths, runner, "bootstrap", "host-vm", "--no-snapshot") == 0
    assert any("rsync -aR" in line and "ansible/posix" in line for line in runner.lines)
    assert runner.lines[-1].endswith("/opt/homelab-automation/vms/stand-ins/host.sh")


def test_a_failed_bootstrap_shows_its_output(
    paths: Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner(PlaybookRun(returncode=1, output="no network\n"))
    assert run(paths, runner, "bootstrap", "host-vm") == 3
    assert "    no network" in capsys.readouterr().err
    assert not any("snap create" in line for line in runner.lines)


def test_a_failed_command_stops_apply(paths: Paths) -> None:
    runner = FakeRunner(fail_on="setup-ssh")
    assert run(paths, runner, "apply", "host-vm") == 3
    assert playbook_runs(runner) == []


def test_an_unknown_vm_is_a_usage_error(paths: Paths) -> None:
    with pytest.raises(SystemExit) as stopped:
        run(paths, FakeRunner(), "apply", "nothing")
    assert stopped.value.code == 2


def test_ctrl_c_has_its_own_exit_code(paths: Paths, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = FakeRunner()

    def interrupt(*_args: object, **_options: object) -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, "run_logged", interrupt)
    assert run(paths, runner, "apply", "host-vm") == 130


def test_logs_are_named_by_time_and_run(paths: Paths, make_session: MakeSession) -> None:
    expected = Path("host-vm/2027-01-01T123000-run1.log")
    assert make_session(FakeRunner()).log_path("run1") == paths.logs / expected


def test_the_default_paths_follow_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    paths = Paths.default()
    assert paths.logs == tmp_path / "homelab-vms"
    assert paths.fleet_config.is_file()
