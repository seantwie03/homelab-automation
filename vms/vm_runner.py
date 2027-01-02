"""Bootstrap homelab VMs and apply playbooks in them, with kslauncher, ssh, and rsync."""

import argparse
import difflib
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import ClassVar, NewType, Protocol, assert_never

import yaml

VmName = NewType("VmName", str)
SnapshotName = NewType("SnapshotName", str)
RoleName = NewType("RoleName", str)
CollectionName = NewType("CollectionName", str)

REMOTE_REPO = "/opt/homelab-automation"
REMOTE_REPORT = "/root/run-report.jsonl"
# In the repository, since Ansible looks for some files next to the playbook. The
# next sync deletes it.
PARTIAL_PLAYBOOK = ".vm-test-partial.yml"
# The ansible_pull role installs the collections there, on the host and in the VM.
COLLECTIONS_DIR = Path("/usr/share/ansible/collections")
BOOTSTRAPPED = SnapshotName("bootstrapped")

SKIP_IN_VM_UNITS = (
    "ansible-pull.service",
    "dnf5-automatic.service",
    "ai-health-monitor.service",
)

# What the report also lists, but format_report does not.
UNREPORTED = ("ok", "skipped")
ERROR_LINES = 20
MAX_DIFF_LINES = 20


# Errors


class ExitCode(IntEnum):
    """Process exit codes, the same as kslauncher's."""

    SUCCESS = 0
    BAD_INPUT = 1
    MISSING_PREREQUISITE = 2
    EXECUTION_FAILED = 3
    INTERRUPTED = 130


class VmTestError(Exception):
    """Expected failure printed to stderr without a traceback."""

    exit_code: ClassVar[ExitCode] = ExitCode.EXECUTION_FAILED


class BadInputError(VmTestError):
    """Invalid arguments, or a file in the repository that cannot be used."""

    exit_code: ClassVar[ExitCode] = ExitCode.BAD_INPUT


class MissingPrerequisiteError(VmTestError):
    """A required program is missing."""

    exit_code: ClassVar[ExitCode] = ExitCode.MISSING_PREREQUISITE


class ExecutionError(VmTestError):
    """A command or a playbook run failed."""


# External commands


@dataclass(frozen=True, slots=True, kw_only=True)
class Result:
    """Outcome of an external command."""

    returncode: int
    stdout: str
    stderr: str


class Runner(Protocol):
    """Runs external commands; tests substitute a fake."""

    def run(
        self,
        args: Sequence[str | Path],
        *,
        cwd: Path | None = None,
        input: str | None = None,
        check: bool = True,
    ) -> Result:
        """Run a command and collect its output."""
        ...

    def run_logged(self, args: Sequence[str | Path], log: Path, *, show: bool) -> int:
        """Run a command, add its output to a log, and return its exit status."""
        ...


class SystemRunner:
    """Runs real commands, without a shell."""

    def __init__(self, *, verbose: bool = False) -> None:
        self.verbose = verbose

    def _argv(self, args: Sequence[str | Path]) -> list[str]:
        argv = [str(arg) for arg in args]
        if self.verbose:
            say(f"+ {shlex.join(argv)}")
        return argv

    def run(
        self,
        args: Sequence[str | Path],
        *,
        cwd: Path | None = None,
        input: str | None = None,
        check: bool = True,
    ) -> Result:
        argv = self._argv(args)
        # Without input, a command such as ssh must not read the caller's.
        stdin = subprocess.DEVNULL if input is None else None
        try:
            completed = subprocess.run(
                argv,
                cwd=cwd,
                input=input,
                stdin=stdin,
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
        except FileNotFoundError as missing:
            raise MissingPrerequisiteError(f"{argv[0]} is not installed") from missing
        result = Result(
            returncode=completed.returncode, stdout=completed.stdout, stderr=completed.stderr
        )
        if check and result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise ExecutionError(
                with_tail(f"{shlex.join(argv)} failed with exit status {result.returncode}", detail)
            )
        return result

    def run_logged(self, args: Sequence[str | Path], log: Path, *, show: bool) -> int:
        argv = self._argv(args)
        log.parent.mkdir(parents=True, exist_ok=True)
        try:
            process = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
            )
        except FileNotFoundError as missing:
            raise MissingPrerequisiteError(f"{argv[0]} is not installed") from missing
        with process, log.open("a", encoding="utf-8", buffering=1) as output:
            assert process.stdout is not None
            for line in process.stdout:
                output.write(line)
                if show:
                    print(line, end="", flush=True)
        return process.returncode


def say(message: str) -> None:
    """Print progress to stderr."""
    print(message, file=sys.stderr, flush=True)


def with_tail(message: str, detail: str) -> str:
    """Add the last lines of a command's output to an error message."""
    lines = detail.splitlines()[-ERROR_LINES:]
    return "\n".join([message, *(f"    {line}" for line in lines)])


# Configuration


@dataclass(frozen=True, slots=True, kw_only=True)
class Paths:
    """Where this host keeps the repository, the logs, and the collections."""

    repo: Path
    logs: Path
    collections: Path

    @classmethod
    def default(cls) -> Paths:
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        return cls(
            repo=Path(__file__).resolve().parent.parent,
            logs=state / "homelab-vms",
            collections=COLLECTIONS_DIR / "ansible_collections",
        )

    @property
    def vms(self) -> Path:
        return self.repo / "vms"

    @property
    def fleet_config(self) -> Path:
        return self.vms / "kslauncher.toml"


@dataclass(frozen=True, slots=True, kw_only=True)
class VmTarget:
    """A VM in vms/kslauncher.toml."""

    name: VmName
    host_name: str
    playbook: str

    @property
    def user_ssh_host(self) -> str:
        return self.name

    @property
    def root_ssh_host(self) -> str:
        return f"{self.name}-root"


@dataclass(frozen=True, slots=True, kw_only=True)
class Collection:
    """A pinned Ansible collection."""

    name: CollectionName
    version: str


def as_mapping(value: object, where: str) -> dict[str, object]:
    """Return a parsed TOML, YAML, or JSON value as a mapping with string keys."""
    if not isinstance(value, dict):
        raise BadInputError(f"{where} is not a mapping")
    return {str(key): item for key, item in value.items()}


def as_list(value: object, where: str) -> list[object]:
    """Return a parsed YAML value as a list."""
    if not isinstance(value, list):
        raise BadInputError(f"{where} is not a list")
    return list(value)


def read_yaml(path: Path) -> object:
    """Parse a YAML file of the repository."""
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise BadInputError(f"cannot read {path}: {error}") from error


def load_vm_targets(config: Path) -> dict[VmName, VmTarget]:
    """Read the VMs, and the host and playbook that each stands for."""
    try:
        data: dict[str, object] = tomllib.loads(config.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise BadInputError(f"cannot read {config}: {error}") from error
    defaults = as_mapping(data.get("defaults", {}), "[defaults]")
    default_vars = as_mapping(defaults.get("vars", {}), "[defaults.vars]")
    targets: dict[VmName, VmTarget] = {}
    for key, value in as_mapping(data.get("vms", {}), "[vms]").items():
        vm = as_mapping(value, f"[vms.{key}]")
        variables = default_vars | as_mapping(vm.get("vars", {}), f"[vms.{key}.vars]")
        host_name = str(variables.get("host_name", key))
        targets[VmName(key)] = VmTarget(
            name=VmName(key),
            host_name=host_name,
            playbook=str(variables.get("playbook", f"{host_name}.yml")),
        )
    return targets


def read_ansible_version(repo: Path) -> str:
    """Read the version that the ansible_pull role installs."""
    defaults = repo / "roles/system/ansible_pull/defaults/main.yml"
    version = as_mapping(read_yaml(defaults), str(defaults)).get("ansible_pip_version")
    if not isinstance(version, str):
        raise BadInputError(f"ansible_pip_version is not a string in {defaults}")
    return version


def read_required_collections(repo: Path) -> list[Collection]:
    """Read the pinned collections from collections/requirements.yml."""
    path = repo / "collections/requirements.yml"
    entries = as_list(as_mapping(read_yaml(path), str(path)).get("collections"), str(path))
    collections: list[Collection] = []
    for value in entries:
        entry = as_mapping(value, f"a collection in {path}")
        name, version = entry.get("name"), entry.get("version")
        if not isinstance(name, str) or name.count(".") != 1 or version is None:
            raise BadInputError(f"a collection in {path} lacks a full name or a version")
        collections.append(Collection(name=CollectionName(name), version=str(version)))
    return collections


def find_local_collections(required: Sequence[Collection], root: Path) -> list[str] | None:
    """Return the directories of the collections and their dependencies below root.

    Return None if one is missing, or has another version than the pinned one.
    """
    pinned = {collection.name: collection.version for collection in required}
    queue = list(pinned)
    found: list[str] = []
    for name in queue:
        directory = name.replace(".", "/")
        manifest = root / directory / "MANIFEST.json"
        if not manifest.is_file():
            return None
        data: object = json.loads(manifest.read_text(encoding="utf-8"))
        info = as_mapping(
            as_mapping(data, str(manifest)).get("collection_info"), f"collection_info in {manifest}"
        )
        if name in pinned and info.get("version") != pinned[name]:
            return None
        found.append(directory)
        dependencies = as_mapping(info.get("dependencies") or {}, f"dependencies in {manifest}")
        queue.extend(CollectionName(new) for new in dependencies if new not in queue)
    return found


# Parts of a playbook


@dataclass(frozen=True, slots=True, kw_only=True)
class Selection:
    """The parts of the host's playbook to run. Nothing selected means all of it."""

    roles: tuple[RoleName, ...] = ()
    pre_tasks: bool = False

    def __bool__(self) -> bool:
        return bool(self.roles) or self.pre_tasks

    def describe(self, playbook: str) -> str:
        """Name what runs, for messages."""
        parts = [f"role {name}" for name in self.roles]
        if self.pre_tasks:
            parts.insert(0, "pre_tasks")
        return f"{', '.join(parts)} of {playbook}" if parts else playbook


def role_name(entry: object) -> RoleName:
    """Return the name of an entry in a play's roles."""
    if isinstance(entry, str):
        return RoleName(entry)
    mapping = as_mapping(entry, "an entry in roles")
    name = mapping.get("role", mapping.get("name"))
    if not isinstance(name, str):
        raise BadInputError("an entry in roles has no name")
    return RoleName(name)


def list_roles(repo: Path) -> set[RoleName]:
    """Return the repository's roles."""
    return {RoleName(path.name) for path in repo.glob("roles/*/*") if path.is_dir()}


def select_from_playbook(repo: Path, playbook: str, selection: Selection) -> str:
    """Return a playbook with only the selected parts of a host's playbook.

    It keeps the play's variables and settings, and those of each role. It runs
    the core role too, which sets facts that other roles use without depending
    on it. A role that the playbook lacks runs with the play's variables.
    """
    path = repo / playbook
    plays = as_list(read_yaml(path), str(path))
    if len(plays) != 1:
        raise BadInputError(f"{path} has {len(plays)} plays, and only one is supported")
    play = as_mapping(plays[0], f"the play in {path}")

    known = list_roles(repo)
    for name in selection.roles:
        if name not in known:
            close = difflib.get_close_matches(name, known)
            hint = f", did you mean {' or '.join(close)}?" if close else ""
            raise BadInputError(f"there is no role {name}{hint}")
    if selection.pre_tasks and not play.get("pre_tasks"):
        raise BadInputError(f"{playbook} has no pre_tasks")

    entries = as_list(play.pop("roles", []), f"roles in {path}")
    pre_tasks = play.pop("pre_tasks", None)
    for section in ("tasks", "post_tasks"):
        play.pop(section, None)
    if selection.pre_tasks:
        play["pre_tasks"] = pre_tasks
    if selection.roles:
        core = RoleName("core")
        chosen = [entry for entry in entries if role_name(entry) in selection.roles]
        present = {role_name(entry) for entry in chosen}
        missing = [name for name in dict.fromkeys(selection.roles) if name not in present]
        ordered: list[object] = [*chosen, *({"role": str(name)} for name in missing)]
        if core not in selection.roles:
            ordered.insert(0, {"role": str(core)})
        play["roles"] = ordered
    return yaml.safe_dump([play], sort_keys=False, explicit_start=True)


# Results of a playbook run


class Status(StrEnum):
    """What the report says about a task."""

    CHANGED = "changed"
    IGNORED = "ignored"
    FAILED = "failed"


@dataclass(frozen=True, slots=True, kw_only=True)
class TaskReport:
    """A task, or an item of its loop, that changed something or failed."""

    status: Status
    task: str
    item: str | None = None
    message: str | None = None
    diff: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class RunReport:
    """What a playbook run did. changed counts tasks, as Ansible's recap does."""

    returncode: int
    tasks: tuple[TaskReport, ...]
    changed: int


def parse_report(text: str, returncode: int) -> RunReport:
    """Parse what the run_report callback plugin wrote, except tasks that did nothing."""

    def optional(entry: Mapping[str, object], key: str) -> str | None:
        value = entry.get(key)
        return None if value is None or value == "" else str(value)

    tasks: list[TaskReport] = []
    changed: int | None = None
    for line in text.splitlines():
        if not line.strip():
            continue
        entry = as_mapping(json.loads(line), "a line of the report")
        if entry.get("status") == "totals":
            changed = int(str(entry.get("changed")))
            continue
        if entry.get("status") in UNREPORTED:
            continue
        result = as_mapping(entry.get("result", {}), "a task's result")
        tasks.append(
            TaskReport(
                status=Status(str(entry.get("status"))),
                task=str(entry.get("task")),
                item=optional(entry, "item"),
                message="\n".join(
                    part for key in ("msg", "stderr") if (part := optional(result, key))
                )
                or None,
                diff=optional(entry, "diff"),
            )
        )
    if changed is None:
        # A playbook that never started, such as one with a syntax error, has no totals.
        if returncode == 0:
            raise ExecutionError("the playbook run left no complete report")
        changed = sum(task.status is Status.CHANGED for task in tasks)
    return RunReport(returncode=returncode, tasks=tuple(tasks), changed=changed)


def format_report(report: RunReport, *, show_diffs: bool) -> str:
    """List the changed tasks, then the failed ones, with their errors."""
    lines: list[str] = []
    order = list(Status)
    for task in sorted(report.tasks, key=lambda task: order.index(task.status)):
        # A playbook that succeeds has handled its failures in a rescue section.
        rescued = task.status is Status.FAILED and report.returncode == 0
        item = "" if task.item is None else f" => {task.item}"
        lines.append(f"{'rescued' if rescued else task.status}: {task.task}{item}")
        if task.status is not Status.CHANGED and task.message:
            lines.extend(f"    {line}" for line in task.message.strip().splitlines()[-ERROR_LINES:])
        if task.status is Status.CHANGED and show_diffs and task.diff:
            diff = task.diff.strip().splitlines()
            lines.extend(f"    {line}" for line in diff[:MAX_DIFF_LINES])
            if len(diff) > MAX_DIFF_LINES:
                lines.append(f"    ... {len(diff) - MAX_DIFF_LINES} more lines in the log")
    return "\n".join(lines)


# Commands


@dataclass(frozen=True, slots=True, kw_only=True)
class Bootstrap:
    """Prepare a VM that was just installed."""

    vm: VmName
    snapshot: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class Sync:
    """Copy the working tree into a VM."""

    vm: VmName


@dataclass(frozen=True, slots=True, kw_only=True)
class Apply:
    """Run a playbook in a VM."""

    vm: VmName
    revert: bool
    snapshot: SnapshotName | None
    sync: bool
    check_idempotence: bool
    test: bool
    playbook: str | None
    tags: str | None
    selection: Selection


@dataclass(frozen=True, slots=True, kw_only=True)
class Test:
    """Run the capability tests in a VM."""

    vm: VmName
    arguments: tuple[str, ...]


type Command = Bootstrap | Sync | Apply | Test


@dataclass(frozen=True, slots=True, kw_only=True)
class VmSession:
    """Does the work in one VM."""

    target: VmTarget
    paths: Paths
    runner: Runner
    verbose: bool
    now: Callable[[], datetime] = datetime.now

    def kslauncher(self, *args: str) -> None:
        # In vms/, it finds the fleet's configuration by itself.
        self.runner.run(["kslauncher", *args], cwd=self.paths.vms)

    def ssh(self, command: str) -> list[str]:
        """Return the command that runs a shell command as root in the VM."""
        return ["ssh", "-o", "BatchMode=yes", self.target.root_ssh_host, command]

    def log_path(self, name: str) -> Path:
        return self.paths.logs / self.target.name / f"{self.now():%Y-%m-%dT%H%M%S}-{name}.log"

    def start(self) -> None:
        """Start the VM, and make sure that the caller can log in to it.

        Each user who works on a VM has their own key. The VM lacks it if another
        user created the VM, or after a revert to a snapshot from before the key
        was added.
        """
        say(f"Starting {self.target.name}, if it is not running")
        self.kslauncher("start", self.target.name, "--wait")
        self.kslauncher("setup-ssh", self.target.name)

    def revert(self, snapshot: SnapshotName | None) -> None:
        say(f"Reverting {self.target.name} to {snapshot or 'its latest snapshot'}")
        chosen = [] if snapshot is None else ["--snap", snapshot]
        self.kslauncher("snap", "revert", self.target.name, *chosen, "--yes")

    def sync(self) -> None:
        """Make the VM's repository the same as the working tree."""
        say("Syncing the working tree")
        remote = f"{self.target.root_ssh_host}:{REMOTE_REPO}"
        sync_files(self.runner, self.paths.repo, f"{remote}/", chown="root:wheel")
        # The history is not in the list of files, but roles and checks use it.
        self.runner.run(
            [
                "rsync",
                "-a",
                "--delete",
                "--chown=root:wheel",
                f"{self.paths.repo}/.git/",
                f"{remote}/.git/",
            ]
        )

    def install_collections(self) -> None:
        """Copy the pinned collections from this host, or install them from Galaxy."""
        root = self.paths.collections
        remote_root = COLLECTIONS_DIR / "ansible_collections"
        local = find_local_collections(read_required_collections(self.paths.repo), root)
        if local is not None:
            say(f"Copying {len(local)} Ansible collections from {root}")
            self.runner.run(self.ssh(f"mkdir -p {remote_root}"))
            destination = f"{self.target.root_ssh_host}:{remote_root}/"
            self.runner.run(["rsync", "-aR", "--chown=root:root", *local, destination], cwd=root)
            return
        say("Installing the Ansible collections from Ansible Galaxy")
        install = (
            f"ansible-galaxy collection install -r {REMOTE_REPO}/collections/requirements.yml"
            f" -p {COLLECTIONS_DIR}"
        )
        self.runner.run(
            self.ssh(
                f"for attempt in 1 2 3; do {install} && exit 0; sleep 10; done; exit 1",
            )
        )

    def create_stand_ins(self) -> None:
        """Create empty stand-ins for data that the host has and its playbook expects."""
        script = self.paths.vms / "stand-ins" / f"{self.target.host_name}.sh"
        if script.is_file():
            say("Creating stand-ins for the host's data")
            remote = f"{REMOTE_REPO}/{script.relative_to(self.paths.repo)}"
            self.runner.run(self.ssh(shlex.quote(remote)))

    def bootstrap(self, *, snapshot: bool) -> None:
        """Install what a playbook run needs, and keep scheduled jobs from running."""
        version = read_ansible_version(self.paths.repo)
        self.start()
        log = self.log_path("bootstrap")
        say(f"Installing Ansible {version}. Output: {log}")
        script = bootstrap_script(version)
        returncode = self.runner.run_logged(self.ssh(script), log, show=self.verbose)
        if returncode != 0:
            raise ExecutionError(
                with_tail(f"bootstrapping {self.target.name} failed", read_log(log))
            )
        self.sync()
        self.install_collections()
        self.create_stand_ins()
        if snapshot:
            say(f"Taking the snapshot {BOOTSTRAPPED}")
            self.kslauncher("snap", "create", self.target.name, "--snap", BOOTSTRAPPED, "--offline")

    def apply(self, command: Apply) -> None:
        """Run a playbook, and a second time if the command asks for it."""
        playbook = command.playbook or self.target.playbook
        partial = (
            select_from_playbook(self.paths.repo, playbook, command.selection)
            if command.selection
            else None
        )
        label = command.selection.describe(playbook)
        if command.revert:
            self.revert(command.snapshot)
        self.start()
        if command.sync:
            self.sync()
        if partial is not None:
            self.runner.run(self.ssh(f"cat > {REMOTE_REPO}/{PARTIAL_PLAYBOOK}"), input=partial)
            playbook = PARTIAL_PLAYBOOK

        self.run_playbook(playbook, command.tags, label, "run1", show_diffs=False)
        if command.check_idempotence:
            second = self.run_playbook(playbook, command.tags, label, "run2", show_diffs=True)
            if second.changed != 0:
                raise ExecutionError(
                    f"the second run changed {count_tasks(second.changed)}, listed above"
                )
            say("The second run changed nothing.")
        if command.test:
            self.test([])

    def test(self, arguments: Sequence[str]) -> None:
        """List failed systemd units, and run the capability tests as the user would.

        h comes from the last playbook run, and the tests from the last sync.
        """
        listed = self.runner.run(self.ssh("systemctl --failed --plain --no-legend"))
        failed_units = [line.split()[0] for line in listed.stdout.splitlines() if line.strip()]
        for unit in failed_units:
            print(f"failed unit: {unit}", flush=True)

        # Nobody can type a password here for the few tests that use sudo.
        rule = "sean ALL=(ALL) NOPASSWD: ALL"
        self.runner.run(
            self.ssh(f"umask 337; echo '{rule}' >/etc/sudoers.d/zz-capability-tests"),
        )
        log = self.log_path("test")
        say(f"Running the capability tests. Output: {log}")
        login_shell = shlex.join(["bash", "-lc", shlex.join(["h", "test", *arguments])])
        command = ["ssh", "-o", "BatchMode=yes", self.target.user_ssh_host, login_shell]
        returncode = self.runner.run_logged(command, log, show=True)
        if returncode != 0:
            raise ExecutionError(f"the capability tests failed with exit status {returncode}")
        if failed_units:
            raise ExecutionError(f"systemd units failed: {', '.join(failed_units)}")

    def run_playbook(
        self, playbook: str, tags: str | None, label: str, name: str, *, show_diffs: bool
    ) -> RunReport:
        """Run a playbook as root in the VM, and list what it changed."""
        log = self.log_path(name)
        say(f"Running {label} ({name}). Output: {log}")
        self.runner.run(self.ssh(f"rm -f {REMOTE_REPORT}"))
        returncode = self.runner.run_logged(
            self.ssh(playbook_command(playbook, tags)), log, show=self.verbose
        )
        written = self.runner.run(self.ssh(f"cat {REMOTE_REPORT}"), check=False)
        report = parse_report(written.stdout, returncode)
        summary = format_report(report, show_diffs=show_diffs)
        if summary:
            print(summary, flush=True)
        if returncode != 0:
            message = f"{label} failed with exit status {returncode}. Output: {log}"
            explained = any(task.status is Status.FAILED for task in report.tasks)
            raise ExecutionError(message if explained else with_tail(message, read_log(log)))
        say(f"Changed: {count_tasks(report.changed)}")
        return report


def count_tasks(number: int) -> str:
    """Return a number of tasks in words."""
    return f"{number} task{'' if number == 1 else 's'}"


def read_log(log: Path) -> str:
    """Return a log's text, or nothing if the command wrote none."""
    return log.read_text(encoding="utf-8") if log.is_file() else ""


def bootstrap_script(ansible_version: str) -> str:
    """Return the script that prepares a VM for its first playbook run."""
    drop_ins = "\n".join(
        f"mkdir -p /etc/systemd/system/{unit}.d\n"
        f"printf '[Unit]\\nConditionVirtualization=no\\n' "
        f"> /etc/systemd/system/{unit}.d/99-skip-in-vm.conf"
        for unit in SKIP_IN_VM_UNITS
    )
    return f"""set -euo pipefail
if [ -f /home/sean/.bashrc ] && [ ! -L /home/sean/.bashrc ]; then
    rm -f /home/sean/.bashrc
fi
dnf install -y python3-libdnf5 python3-pip git wget hostname rsync
python3 -m pip install {shlex.quote(f"ansible-core~={ansible_version}")}
{drop_ins}
systemctl daemon-reload
mkdir -p {REMOTE_REPO}
"""


def playbook_command(playbook: str, tags: str | None) -> str:
    """Return the shell command that runs a playbook in the VM."""
    environment = {
        "ANSIBLE_CONFIG": f"{REMOTE_REPO}/ansible.cfg",
        "ANSIBLE_CALLBACK_PLUGINS": f"{REMOTE_REPO}/callback_plugins",
        "ANSIBLE_CALLBACKS_ENABLED": "run_report",
        "RUN_REPORT_FILE": REMOTE_REPORT,
        "PYTHONUNBUFFERED": "True",
    }
    settings = [f"{name}={value}" for name, value in environment.items()]
    filters = ["--tags", tags] if tags else []
    run = shlex.join(["env", *settings, "ansible-playbook", "--diff", *filters, playbook])
    return f"cd {REMOTE_REPO} && {run}"


def list_repo_files(runner: Runner, repo: Path) -> list[str]:
    """List the files to sync: tracked, or new and not ignored by Git."""
    listed = runner.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=repo
    )
    names = sorted({name for name in listed.stdout.split("\0") if name})
    # Git still lists a tracked file that was deleted but not committed.
    return [name for name in names if (repo / name).is_symlink() or (repo / name).is_file()]


def sync_files(runner: Runner, repo: Path, destination: str, *, chown: str | None = None) -> None:
    """Make the destination's files the same as the repository's, as a pull would.

    Files that Git ignores are not sent, and the destination keeps its own, such
    as the machine-specific.conf links that roles create.
    """
    names = list_repo_files(runner, repo)
    with tempfile.TemporaryDirectory(prefix="vm-test-sync-") as staging:
        runner.run(
            ["rsync", "-a", "--from0", "--files-from=-", f"{repo}/", f"{staging}/"],
            input="\0".join(names),
        )
        # rsync gives the destination the mode of this directory, which is private.
        Path(staging).chmod(stat.S_IMODE(repo.stat().st_mode))
        # The r modifier applies .gitignore only to deletion in the destination,
        # so a tracked file that matches it is still sent. rsync reads those rules
        # there, so it must delete only after .gitignore has arrived.
        runner.run(
            [
                "rsync",
                "-a",
                "--delete-after",
                "--omit-dir-times",
                "--exclude=/.git",
                "--filter=dir-merge,-r .gitignore",
                *([f"--chown={chown}"] if chown else []),
                f"{staging}/",
                destination,
            ]
        )


# Command line


def build_parser(vm_names: Sequence[VmName]) -> argparse.ArgumentParser:
    """Return the parser for vm-test.py's arguments."""
    parser = argparse.ArgumentParser(
        prog="vm-test.py",
        description="Bootstrap homelab VMs and apply playbooks in them, with kslauncher.",
        epilog="Exit status: 0 success, 1 bad input, 2 wrong arguments or a missing program, "
        "3 a command or playbook failed, or a second run made changes.",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "vm", choices=vm_names, metavar="VM", help=f"One of: {', '.join(vm_names)}."
    )
    common.add_argument(
        "-v", "--verbose", action="store_true", help="Show each command and all output."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    bootstrap = commands.add_parser(
        "bootstrap", parents=[common], help="Prepare a VM that was just installed."
    )
    bootstrap.add_argument(
        "--no-snapshot",
        action="store_true",
        help=f"Do not take the offline snapshot '{BOOTSTRAPPED}' at the end.",
    )

    commands.add_parser(
        "sync", parents=[common], help=f"Copy the working tree to {REMOTE_REPO} in the VM."
    )

    apply = commands.add_parser(
        "apply", parents=[common], help="Copy the working tree, and run the host's playbook."
    )
    apply.add_argument(
        "--revert",
        nargs="?",
        const="",
        metavar="SNAP",
        help="Revert the VM first, to its latest snapshot if SNAP is omitted.",
    )
    apply.add_argument(
        "--no-sync", action="store_true", help="Use the files that are already in the VM."
    )
    apply.add_argument(
        "--check-idempotence",
        action="store_true",
        help="Run the playbook a second time, and fail if that changes anything.",
    )
    apply.add_argument(
        "--role",
        action="append",
        default=[],
        metavar="NAME",
        help="Run only this role, with core, its dependencies, and the playbook's variables. "
        "Can be repeated.",
    )
    apply.add_argument(
        "--pre-tasks", action="store_true", help="Run only the playbook's pre_tasks."
    )
    apply.add_argument(
        "--test", action="store_true", help="Run the capability tests afterwards, as 'test' does."
    )
    apply.add_argument("--playbook", help="Run this playbook instead of the host's.")
    apply.add_argument("--tags", help="Run only tasks with these tags.")

    test = commands.add_parser(
        "test",
        parents=[common],
        help="Copy the working tree, run the capability tests, and list failed systemd units.",
    )
    test.add_argument(
        "arguments",
        nargs=argparse.REMAINDER,
        metavar="...",
        help="Everything after VM goes to pytest, such as -k podman.",
    )
    return parser


def parse_command(args: argparse.Namespace) -> Command:
    """Turn the parsed arguments into a typed command."""
    vm = VmName(args.vm)
    match args.command:
        case "bootstrap":
            return Bootstrap(vm=vm, snapshot=not args.no_snapshot)
        case "sync":
            return Sync(vm=vm)
        case "apply":
            return Apply(
                vm=vm,
                revert=args.revert is not None,
                snapshot=SnapshotName(args.revert) if args.revert else None,
                sync=not args.no_sync,
                check_idempotence=args.check_idempotence,
                test=args.test,
                playbook=args.playbook,
                tags=args.tags,
                selection=Selection(
                    roles=tuple(RoleName(name) for name in args.role), pre_tasks=args.pre_tasks
                ),
            )
        case "test":
            return Test(vm=vm, arguments=tuple(args.arguments))
        case unknown:
            raise BadInputError(f"unknown command {unknown}")


def execute(command: Command, session: VmSession) -> None:
    """Run a command."""
    match command:
        case Bootstrap(snapshot=snapshot):
            session.bootstrap(snapshot=snapshot)
        case Sync():
            session.start()
            session.sync()
        case Apply():
            session.apply(command)
        case Test(arguments=arguments):
            session.start()
            session.sync()
            session.test(arguments)
        case unreachable:
            assert_never(unreachable)


def main(
    argv: Sequence[str] | None = None,
    *,
    paths: Paths | None = None,
    runner: Runner | None = None,
) -> int:
    """Run vm-test.py, and return its exit code."""
    paths = paths or Paths.default()
    try:
        targets = load_vm_targets(paths.fleet_config)
        args = build_parser(sorted(targets)).parse_args(argv)
        command = parse_command(args)
        session = VmSession(
            target=targets[command.vm],
            paths=paths,
            runner=runner or SystemRunner(verbose=args.verbose),
            verbose=args.verbose,
        )
        execute(command, session)
    except VmTestError as error:
        print(f"vm-test.py: {error}", file=sys.stderr)
        return error.exit_code
    except KeyboardInterrupt:
        print("vm-test.py: interrupted", file=sys.stderr)
        return ExitCode.INTERRUPTED
    return ExitCode.SUCCESS
