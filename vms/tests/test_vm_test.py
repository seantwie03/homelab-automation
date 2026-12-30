"""Tests for vm-test.py's own logic; they need no VM."""

from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SPEC = importlib.util.spec_from_file_location("vm_test", Path(__file__).parents[1] / "vm-test.py")
assert SPEC is not None and SPEC.loader is not None
vm_test = importlib.util.module_from_spec(SPEC)
sys.modules["vm_test"] = vm_test
SPEC.loader.exec_module(vm_test)

TARGET = vm_test.VmTarget(name="test-vm", host_name="test", playbook="test.yml")


def entry(status: str, **values: str) -> dict[str, str | None]:
    return {
        "status": status,
        "role": None,
        "task": "a task",
        "item": None,
        "msg": None,
        "stderr": None,
        "diff": None,
        **values,
    }


class SyncTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / "repo"
        self.dest = Path(temporary.name) / "dest"
        self.repo.mkdir()
        self.dest.mkdir()
        self.git("init", "-q")
        self.write(".gitignore", "machine-specific.conf\n.logs/*\n")
        self.write("tracked.yml", "tracked")
        self.write("deleted.yml", "deleted")
        self.write("dir/forced/machine-specific.conf", "tracked although ignored")
        self.git("add", "-f", ".")
        self.write("untracked.yml", "untracked")
        self.write("dir/machine-specific.conf", "the workstation's")
        (self.repo / "link").symlink_to("/nonexistent")
        (self.repo / "deleted.yml").unlink()

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def write(self, name: str, text: str, root: Path | None = None) -> None:
        path = (root or self.repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def sync(self) -> None:
        with redirect_stderr(io.StringIO()):
            vm_test.sync_files(self.repo, f"{self.dest}/")

    def test_lists_what_a_pull_would_bring(self) -> None:
        self.assertEqual(
            vm_test.list_repo_files(self.repo),
            [".gitignore", "dir/forced/machine-specific.conf", "link", "tracked.yml", "untracked.yml"],
        )

    def test_sends_files_and_leaves_out_ignored_ones_and_git(self) -> None:
        self.sync()
        self.assertEqual((self.dest / "untracked.yml").read_text(), "untracked")
        self.assertTrue((self.dest / "dir/forced/machine-specific.conf").exists())
        self.assertTrue((self.dest / "link").is_symlink())
        self.assertFalse((self.dest / "dir/machine-specific.conf").exists())
        self.assertFalse((self.dest / ".git").exists())

    def test_deletes_removed_files_but_keeps_the_vms_ignored_ones(self) -> None:
        self.write("deleted.yml", "old", self.dest)
        self.write("old-role/tasks/main.yml", "old", self.dest)
        self.write("dir/machine-specific.conf", "the VM's", self.dest)
        self.sync()
        self.assertFalse((self.dest / "deleted.yml").exists())
        self.assertFalse((self.dest / "old-role").exists())
        self.assertEqual((self.dest / "dir/machine-specific.conf").read_text(), "the VM's")


class ReportTest(unittest.TestCase):
    def test_parses_json_lines(self) -> None:
        self.assertEqual(vm_test.parse_report('{"status": "changed"}\n\n'), [{"status": "changed"}])
        self.assertEqual(vm_test.parse_report(""), [])

    def test_names_role_and_item_and_puts_failures_last(self) -> None:
        text = vm_test.format_report(
            [
                entry("failed", msg="no such package"),
                entry("changed", role="nfs", item="/srv/tier1", diff="-a\n+b"),
            ],
            show_diffs=False,
        )
        self.assertEqual(
            text, "changed: nfs : a task => /srv/tier1\nfailed: a task\n    no such package"
        )

    def test_shows_an_item_of_zero(self) -> None:
        text = vm_test.format_report([{**entry("changed"), "item": 0}], show_diffs=False)
        self.assertEqual(text, "changed: a task => 0")

    def test_shortens_long_diffs(self) -> None:
        diff = "\n".join(f"+{number}" for number in range(vm_test.MAX_DIFF_LINES + 5))
        text = vm_test.format_report([entry("changed", diff=diff)], show_diffs=True)
        self.assertIn("... 5 more lines in the log", text)


class ApplyTest(unittest.TestCase):
    def apply(self, *runs: tuple[int, list[dict[str, str | None]]]) -> tuple[int, int]:
        """Return apply's exit code, and how often it ran the playbook."""
        with (
            mock.patch.object(vm_test, "run_kslauncher"),
            mock.patch.object(vm_test, "sync_repo"),
            mock.patch.object(vm_test, "run_playbook_once", side_effect=runs) as run,
            redirect_stderr(io.StringIO()),
        ):
            returncode = vm_test.apply_playbook(
                TARGET,
                playbook="test.yml",
                revert=None,
                do_sync=True,
                check_idempotence=True,
                tags=None,
            )
        return returncode, run.call_count

    def test_passes_when_the_second_run_changes_nothing(self) -> None:
        self.assertEqual(self.apply((0, [entry("changed")]), (0, [])), (0, 2))

    def test_fails_when_the_second_run_changes_something(self) -> None:
        self.assertEqual(self.apply((0, []), (0, [entry("changed")])), (1, 2))

    def test_stops_when_the_first_run_fails(self) -> None:
        self.assertEqual(self.apply((2, [entry("failed")])), (2, 1))

    def test_returns_the_second_runs_failure(self) -> None:
        self.assertEqual(self.apply((0, []), (4, [entry("failed")])), (4, 2))


class RunLoggedTest(unittest.TestCase):
    def test_saves_output_and_returns_the_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "vm" / "run.log"
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(io.StringIO()):
                returncode = vm_test.run_logged(["sh", "-c", "echo out; echo err >&2; exit 3"], log)
            self.assertEqual(returncode, 3)
            self.assertEqual(log.read_text(), "out\nerr\n")
            self.assertEqual(output.getvalue(), "out\nerr\n")


if __name__ == "__main__":
    unittest.main()
