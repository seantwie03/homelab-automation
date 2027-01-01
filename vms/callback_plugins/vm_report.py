"""Write each changed or failed task to a JSON Lines file, for vm-test.py."""

import json
import os
from pathlib import Path
from typing import override

from ansible.executor.stats import AggregateStats
from ansible.executor.task_result import CallbackTaskResult
from ansible.plugins.callback import CallbackBase

DOCUMENTATION = """
name: vm_report
type: notification
short_description: Write changed and failed tasks to a JSON Lines file
description: >-
    Writes one JSON object per changed or failed task, or per item of a loop. The
    last line has the play's totals, so a file without it is incomplete.
requirements: The environment variable VM_REPORT_FILE, naming the file to write.
"""


class CallbackModule(CallbackBase):
    """Report changed and failed tasks while the normal output is printed."""

    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "vm_report"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self) -> None:
        super().__init__()
        name = os.environ.get("VM_REPORT_FILE")
        self.path: Path | None = Path(name) if name else None
        if self.path is None:
            self.disabled = True
        else:
            self.path.write_text("", encoding="utf-8")

    def _write(self, entry: dict[str, object]) -> None:
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as report:
                report.write(json.dumps(entry, default=str) + "\n")

    def _write_task(self, status: str, result: CallbackTaskResult) -> None:
        data = result.result
        diff = data.get("diff")
        self._write(
            {
                "status": status,
                # Starts with the name of its role.
                "task": result.task_name,
                "item": self._get_item_label(data) if "ansible_loop_var" in data else None,
                "msg": data.get("msg"),
                "stderr": data.get("stderr"),
                "diff": self._get_diff(diff) if diff else None,
            }
        )

    @override
    def v2_runner_on_ok(self, result: CallbackTaskResult) -> None:
        # A loop's items are reported one by one.
        if result.is_changed() and "results" not in result.result:
            self._write_task("changed", result)

    @override
    def v2_runner_item_on_ok(self, result: CallbackTaskResult) -> None:
        if result.is_changed():
            self._write_task("changed", result)

    @override
    def v2_runner_on_failed(self, result: CallbackTaskResult, ignore_errors: bool = False) -> None:
        if "results" not in result.result:
            self._write_task("ignored" if ignore_errors else "failed", result)

    @override
    def v2_runner_item_on_failed(self, result: CallbackTaskResult) -> None:
        self._write_task("ignored" if result.task.ignore_errors else "failed", result)

    @override
    def v2_runner_on_unreachable(self, result: CallbackTaskResult) -> None:
        self._write_task("failed", result)

    @override
    def v2_playbook_on_stats(self, stats: AggregateStats) -> None:
        self._write({"status": "totals", "changed": sum(stats.changed.values())})
