"""Tests for the results of a playbook run, and for the plugin that records them."""

import json
from pathlib import Path
from unittest.mock import create_autospec

import pytest
from ansible.executor.stats import AggregateStats
from ansible.executor.task_result import CallbackTaskResult
from fakes import report_line, totals

from run_report import CallbackModule
from vm_runner import MAX_DIFF_LINES, ExecutionError, Status, format_report, parse_report


def test_tasks_and_totals_are_parsed() -> None:
    lines = [report_line("changed", item=0, msg=""), "", totals(1)]
    report = parse_report("\n".join(lines), 0)
    assert report.changed == 1
    (task,) = report.tasks
    assert (task.status, task.item, task.message) == (Status.CHANGED, "0", None)


def test_tasks_that_did_nothing_are_left_out() -> None:
    lines = [report_line("ok"), '{"status": "skipped", "task": "a task", "item": null}', totals(0)]
    assert parse_report("\n".join(lines), 0).tasks == ()


def test_a_successful_run_without_totals_is_an_error() -> None:
    with pytest.raises(ExecutionError, match="no complete report"):
        parse_report(report_line("changed"), 0)


def test_a_failed_run_may_lack_totals() -> None:
    assert parse_report("", 4).tasks == ()


def test_changes_come_first_and_failures_last_with_their_errors() -> None:
    lines = [
        report_line("failed", msg="no such package", stderr="details"),
        report_line("changed", item="/srv", diff="-a\n+b"),
        totals(1),
    ]
    text = format_report(parse_report("\n".join(lines), 2), show_diffs=False)
    assert text.splitlines() == [
        "changed: a task => /srv",
        "failed: a task",
        "    no such package",
        "    details",
    ]


def test_a_failure_in_a_successful_run_was_rescued() -> None:
    report = parse_report(f"{report_line('failed')}\n{totals(0)}", 0)
    assert format_report(report, show_diffs=False) == "rescued: a task"


def test_long_diffs_are_shortened() -> None:
    diff = "\n".join(f"+{number}" for number in range(MAX_DIFF_LINES + 5))
    report = parse_report(f"{report_line('changed', diff=diff)}\n{totals(1)}", 0)
    text = format_report(report, show_diffs=True)
    assert "+0" in text
    assert text.endswith("... 5 more lines in the log")


def result(
    data: dict[str, object], *, ignore_errors: bool = False, loop: bool = False
) -> CallbackTaskResult:
    """Return a stand-in, since building a real one needs Ansible's internals."""
    stand_in = create_autospec(CallbackTaskResult, instance=True)
    stand_in.result = data
    stand_in.is_changed.return_value = bool(data.get("changed"))
    stand_in.task_name = "a task"
    stand_in.task.ignore_errors = ignore_errors
    stand_in.task.loop = ["x"] if loop else None
    return stand_in


def test_the_plugin_writes_what_the_runner_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "report.jsonl"
    monkeypatch.setenv("RUN_REPORT_FILE", str(path))
    plugin = CallbackModule()
    plugin.v2_runner_on_ok(result({"changed": False}))
    plugin.v2_runner_on_ok(result({"changed": True, "diff": {"before": "a\n", "after": "b\n"}}))
    # A loop is reported by its items.
    plugin.v2_runner_on_ok(result({"changed": True, "results": [{}]}, loop=True))
    item: dict[str, object] = {"changed": True, "ansible_loop_var": "item", "item": "x"}
    plugin.v2_runner_item_on_ok(result(item))
    plugin.v2_runner_on_failed(result({"failed": True, "msg": "broken"}), ignore_errors=True)
    plugin.v2_runner_on_failed(result({"failed": True, "msg": "broken"}))
    plugin.v2_runner_item_on_failed(result({**item, "msg": "broken"}, ignore_errors=True))
    plugin.v2_runner_on_unreachable(result({"unreachable": True, "msg": "gone"}))
    stats = AggregateStats()
    stats.increment("changed", "localhost")
    plugin.v2_playbook_on_stats(stats)

    report = parse_report(path.read_text(encoding="utf-8"), 2)
    assert [task.status.value for task in report.tasks] == [
        "changed",
        "changed",
        "ignored",
        "failed",
        "ignored",
        "failed",
    ]
    assert report.tasks[0].diff is not None and "+b" in report.tasks[0].diff
    assert report.tasks[1].item == "x"
    assert report.changed == 1


@pytest.fixture
def report_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "report.jsonl"
    monkeypatch.setenv("RUN_REPORT_FILE", str(path))
    return path


def entries(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_the_plugin_writes_whole_results_but_only_the_names_of_skipped_tasks(
    report_file: Path,
) -> None:
    plugin = CallbackModule()
    plugin.v2_runner_on_ok(
        result({"changed": False, "stdout": "text", "_ansible_no_log": False, "diff": []})
    )
    plugin.v2_runner_on_skipped(result({"skip_reason": "Conditional result was False"}))
    ok, skipped = entries(report_file)
    assert ok == {
        "status": "ok",
        "task": "a task",
        "item": None,
        "diff": None,
        "result": {"changed": False, "stdout": "text"},
    }
    assert skipped == {"status": "skipped", "task": "a task", "item": None}


def test_diffs_have_no_color_codes(report_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ansible.utils.color.ANSIBLE_COLOR", True)
    diff = {"before": "a\n", "after": "b\n"}
    plugin = CallbackModule()
    assert "\x1b" in plugin._get_diff(diff)
    plugin.v2_runner_on_ok(result({"changed": True, "diff": diff}))
    (entry,) = entries(report_file)
    assert "\x1b" not in str(entry["diff"])
    assert "-a\n+b\n" in str(entry["diff"])


def test_a_module_with_its_own_results_is_not_taken_for_a_loop(report_file: Path) -> None:
    plugin = CallbackModule()
    plugin.v2_runner_on_ok(result({"changed": True, "results": ["Installed: jq"]}))
    (entry,) = entries(report_file)
    assert entry["status"] == "changed"


def test_a_loop_without_items_is_reported_once(report_file: Path) -> None:
    plugin = CallbackModule()
    plugin.v2_runner_on_skipped(result({"results": []}, loop=True))
    plugin.v2_runner_item_on_skipped(result({"ansible_loop_var": "item", "item": "x"}, loop=True))
    plugin.v2_runner_on_skipped(result({"results": [{}]}, loop=True))
    assert [entry["item"] for entry in entries(report_file)] == [None, "x"]


def test_the_totals_are_those_of_the_recap(report_file: Path) -> None:
    stats = AggregateStats()
    for name, count in {"ok": 5, "changed": 2, "dark": 1, "failures": 3, "skipped": 4}.items():
        for _ in range(count):
            stats.increment(name, "localhost")
    CallbackModule().v2_playbook_on_stats(stats)
    assert entries(report_file) == [
        {
            "status": "totals",
            "ok": 5,
            "changed": 2,
            "unreachable": 1,
            "failed": 3,
            "skipped": 4,
            "rescued": 0,
            "ignored": 0,
        }
    ]


def test_the_plugin_is_disabled_without_a_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RUN_REPORT_FILE", raising=False)
    assert CallbackModule().disabled
