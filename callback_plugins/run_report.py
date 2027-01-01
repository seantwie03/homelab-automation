"""Write what each task of a playbook run did to a JSON Lines file."""

import json
import os
import re
from pathlib import Path
from typing import override

from ansible.executor.stats import AggregateStats
from ansible.executor.task_result import CallbackTaskResult
from ansible.plugins.callback import CallbackBase

DOCUMENTATION = """
name: run_report
type: notification
short_description: Write the results of all tasks to a JSON Lines file
description: >-
    Writes one JSON object per task, or per item of a loop. Its status is ok,
    changed, failed, ignored, or skipped. All but a skipped one have the task's
    whole result. The last line has the play's totals, so a file without it is
    incomplete, and the run did not finish.
requirements: The environment variable RUN_REPORT_FILE, naming the file to write.
"""

# Ansible colors diffs when its output goes to a terminal, as with "h apply".
COLOR_CODE = re.compile(r"\x1b\[[0-9;]*m")


def has_items(result: CallbackTaskResult) -> bool:
    """Whether a result only sums up a loop's items, which were reported one by one.

    Some modules, such as dnf, also call a part of their result "results".
    """
    return bool(result.task.loop) and bool(result.result.get("results"))


class CallbackModule(CallbackBase):
    """Report all tasks while the normal output is printed."""

    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "run_report"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self) -> None:
        super().__init__()
        name = os.environ.get("RUN_REPORT_FILE")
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
        # Ansible has already censored the result of a task with no_log.
        data = result.result
        entry: dict[str, object] = {
            "status": status,
            # Starts with the name of its role.
            "task": result.task_name,
            "item": self._get_item_label(data) if "ansible_loop_var" in data else None,
        }
        if status != "skipped":
            diff = data.get("diff")
            entry["diff"] = COLOR_CODE.sub("", self._get_diff(diff)) if diff else None
            # Without the diff, and without Ansible's internal values.
            entry["result"] = self._dump_results(data, serialize=False)
        self._write(entry)

    @override
    def v2_runner_on_ok(self, result: CallbackTaskResult) -> None:
        if not has_items(result):
            self.v2_runner_item_on_ok(result)

    @override
    def v2_runner_item_on_ok(self, result: CallbackTaskResult) -> None:
        self._write_task("changed" if result.is_changed() else "ok", result)

    @override
    def v2_runner_on_skipped(self, result: CallbackTaskResult) -> None:
        if not has_items(result):
            self.v2_runner_item_on_skipped(result)

    @override
    def v2_runner_item_on_skipped(self, result: CallbackTaskResult) -> None:
        self._write_task("skipped", result)

    @override
    def v2_runner_on_failed(self, result: CallbackTaskResult, ignore_errors: bool = False) -> None:
        if not has_items(result):
            self._write_task("ignored" if ignore_errors else "failed", result)

    @override
    def v2_runner_item_on_failed(self, result: CallbackTaskResult) -> None:
        self._write_task("ignored" if result.task.ignore_errors else "failed", result)

    @override
    def v2_runner_on_unreachable(self, result: CallbackTaskResult) -> None:
        self._write_task("failed", result)

    @override
    def v2_playbook_on_stats(self, stats: AggregateStats) -> None:
        """Write the same totals as Ansible's recap, which count tasks and not items."""
        totals = {
            "ok": stats.ok,
            "changed": stats.changed,
            "unreachable": stats.dark,
            "failed": stats.failures,
            "skipped": stats.skipped,
            "rescued": stats.rescued,
            "ignored": stats.ignored,
        }
        self._write(
            {"status": "totals"} | {name: sum(hosts.values()) for name, hosts in totals.items()}
        )
