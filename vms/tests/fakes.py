"""Test doubles."""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from vm_runner import REMOTE_REPORT, ExecutionError, Result


def report_line(
    status: str, *, item: object = None, diff: str | None = None, **result: object
) -> str:
    """Return a line that the callback plugin would write for a task."""
    return json.dumps(
        {"status": status, "task": "a task", "item": item, "diff": diff, "result": result}
    )


def totals(changed: int) -> str:
    """Return the line that ends a complete report."""
    return json.dumps({"status": "totals", "changed": changed})


@dataclass(frozen=True, slots=True, kw_only=True)
class PlaybookRun:
    """What a fake playbook run prints, reports, and returns."""

    returncode: int = 0
    report: str = field(default_factory=lambda: totals(0))
    output: str = "PLAY RECAP\n"


class FakeRunner:
    """Records commands instead of running them, and plays back playbook runs."""

    def __init__(
        self, *runs: PlaybookRun, fail_on: str | None = None, failed_units: str = ""
    ) -> None:
        self.runs = list(runs)
        self.fail_on = fail_on
        self.failed_units = failed_units
        self.calls: list[list[str]] = []
        self.inputs: list[str | None] = []
        self.shown: list[bool] = []
        self.report = ""

    def run(
        self,
        args: Sequence[str | Path],
        *,
        cwd: Path | None = None,
        input: str | None = None,
        check: bool = True,
    ) -> Result:
        argv = self._record(args, input)
        if self.fail_on is not None and self.fail_on in " ".join(argv):
            raise ExecutionError(f"{argv[0]} failed")
        if argv[-1] == f"cat {REMOTE_REPORT}":
            return Result(returncode=0, stdout=self.report, stderr="")
        if "systemctl --failed" in argv[-1]:
            return Result(returncode=0, stdout=self.failed_units, stderr="")
        return Result(returncode=0, stdout="", stderr="")

    def run_logged(self, args: Sequence[str | Path], log: Path, *, show: bool) -> int:
        self._record(args, None)
        self.shown.append(show)
        run = self.runs.pop(0) if self.runs else PlaybookRun()
        self.report = run.report
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(run.output, encoding="utf-8")
        return run.returncode

    def _record(self, args: Sequence[str | Path], input: str | None) -> list[str]:
        argv = [str(arg) for arg in args]
        self.calls.append(argv)
        self.inputs.append(input)
        return argv

    @property
    def lines(self) -> list[str]:
        """Return the recorded commands, one string each."""
        return [" ".join(argv) for argv in self.calls]

    def index(self, text: str) -> int:
        """Return the position of the first command that contains a text."""
        return next(number for number, line in enumerate(self.lines) if text in line)
