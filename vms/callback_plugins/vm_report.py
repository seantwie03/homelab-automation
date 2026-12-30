"""Write each changed or failed task to a JSON Lines file, for vm-test.py."""

from __future__ import annotations

import json
import os

from ansible.plugins.callback import CallbackBase

DOCUMENTATION = """
name: vm_report
type: notification
short_description: Write changed and failed tasks to a JSON Lines file
description: Writes one JSON object per changed or failed task, or per item of a loop.
requirements: The environment variable VM_REPORT_FILE, naming the file to write.
"""


class CallbackModule(CallbackBase):
    """Report changed and failed tasks while the normal output is printed."""

    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "vm_report"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self):
        super().__init__()
        self.path = os.environ.get("VM_REPORT_FILE")
        if not self.path:
            self.disabled = True
            return
        with open(self.path, "w", encoding="utf-8"):
            pass

    def _write(self, status, result):
        data = result._result
        task = result._task
        role = task._role.get_name() if task._role else None
        diff = data.get("diff")
        entry = {
            "status": status,
            "role": role,
            "task": task.name or task.action,
            "item": self._get_item_label(data) if "ansible_loop_var" in data else None,
            "msg": data.get("msg"),
            "stderr": data.get("stderr"),
            "diff": self._get_diff(diff) if diff else None,
        }
        with open(self.path, "a", encoding="utf-8") as report:
            report.write(json.dumps(entry, default=str) + "\n")

    def v2_runner_on_ok(self, result):
        # A loop's items are reported one by one.
        if result._result.get("changed") and "results" not in result._result:
            self._write("changed", result)

    def v2_runner_item_on_ok(self, result):
        if result._result.get("changed"):
            self._write("changed", result)

    def v2_runner_on_failed(self, result, ignore_errors=False):
        if "results" not in result._result:
            self._write("ignored" if ignore_errors else "failed", result)

    def v2_runner_item_on_failed(self, result):
        self._write("ignored" if result._task.ignore_errors else "failed", result)

    def v2_runner_on_unreachable(self, result):
        self._write("failed", result)
