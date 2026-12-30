#!/usr/bin/env python3
"""Thin homelab VM bootstrap and playbook runner built on kslauncher."""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

VMS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VMS_DIR.parent
FLEET_CONFIG = VMS_DIR / "kslauncher.toml"
ANSIBLE_PULL_DEFAULTS = REPO_ROOT / "roles/system/ansible_pull/defaults/main.yml"
COLLECTIONS_REQUIREMENTS = REPO_ROOT / "collections/requirements.yml"
LOCAL_COLLECTIONS_ROOT = Path.home() / ".ansible/collections/ansible_collections"
REMOTE_COLLECTIONS_ROOT = "/root/.ansible/collections/ansible_collections"
REMOTE_REPO = "/opt/homelab-automation"

SKIP_IN_VM_UNITS = (
    "ansible-pull.service",
    "dnf5-automatic.service",
    "ai-health-monitor.service",
)

LOG_ROOT = Path.home() / ".local/state/homelab-vms"
REMOTE_REPORT = "/root/vm-report.jsonl"
MAX_DIFF_LINES = 20


@dataclass(frozen=True, slots=True)
class VmTarget:
    """Resolved VM entry from vms/kslauncher.toml."""

    name: str
    host_name: str
    playbook: str

    @property
    def root_ssh_host(self) -> str:
        return f"{self.name}-root"


def load_vm_targets(config_path: Path = FLEET_CONFIG) -> dict[str, VmTarget]:
    """Load VM names and playbook mappings from vms/kslauncher.toml."""
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    default_vars = data.get("defaults", {}).get("vars", {})
    raw_vms = data.get("vms", {})
    targets: dict[str, VmTarget] = {}
    for vm_name, vm_cfg in raw_vms.items():
        merged_vars = {**default_vars, **vm_cfg.get("vars", {})}
        host_name = str(merged_vars.get("host_name", vm_name))
        playbook = str(merged_vars.get("playbook", f"{host_name}.yml"))
        targets[vm_name] = VmTarget(name=vm_name, host_name=host_name, playbook=playbook)
    return targets


def read_ansible_pip_version() -> str:
    """Read ansible_pip_version from roles/system/ansible_pull/defaults/main.yml."""
    text = ANSIBLE_PULL_DEFAULTS.read_text(encoding="utf-8")
    match = re.search(r'^ansible_pip_version:\s*"([^"]+)"\s*$', text, re.MULTILINE)
    if match is None:
        raise RuntimeError(f"ansible_pip_version not found in {ANSIBLE_PULL_DEFAULTS}")
    return match.group(1)


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a command, echoing it to stderr, and raise on failure."""
    print(f"+ {shlex.join(cmd)}", file=sys.stderr)
    return subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        capture_output=capture_output,
        check=True,
    )


def run_kslauncher(*args: str) -> None:
    """Invoke kslauncher from vms/ so CWD auto-discovery selects vms/kslauncher.toml."""
    run_cmd(["kslauncher", *args], cwd=VMS_DIR)


def ssh_run(
    target: VmTarget,
    remote_cmd: str,
    *,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Execute a shell command as root inside the VM over kslauncher's SSH config."""
    return run_cmd(
        ["ssh", "-o", "BatchMode=yes", target.root_ssh_host, remote_cmd],
        capture_output=capture_output,
    )


def list_repo_files(repo: Path = REPO_ROOT) -> list[str]:
    """List the files a sync sends: tracked, or untracked and not ignored by Git."""
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    )
    names = sorted({name for name in result.stdout.split("\0") if name})
    # Git still lists a tracked file that was deleted but not committed.
    return [name for name in names if (repo / name).is_symlink() or (repo / name).is_file()]


def sync_files(repo: Path, dest: str) -> None:
    """Make dest match the repository's files, as if it had pulled them.

    Files that Git ignores are not sent, and dest keeps its own, such as the
    machine-specific.conf links that roles create.
    """
    with tempfile.TemporaryDirectory(prefix="vm-test-sync-") as staging:
        subprocess.run(
            ["rsync", "-a", "--from0", "--files-from=-", f"{repo}/", f"{staging}/"],
            input="\0".join(list_repo_files(repo)),
            text=True,
            check=True,
        )
        # The r modifier applies .gitignore only to deletion in dest, so a
        # tracked file that matches it is still sent. rsync reads those rules
        # from dest, so it must delete only after .gitignore has arrived.
        run_cmd(
            [
                "rsync",
                "-a",
                "--delete-after",
                "--omit-dir-times",
                "--filter=dir-merge,-r .gitignore",
                *(["--chown=root:wheel"] if ":" in dest else []),
                f"{staging}/",
                dest,
            ]
        )


def sync_repo(target: VmTarget) -> None:
    """Sync the local working tree into /opt/homelab-automation inside the VM."""
    sync_files(REPO_ROOT, f"{target.root_ssh_host}:{REMOTE_REPO}/")


def read_required_collections() -> list[tuple[str, str]]:
    """Parse (name, version) pairs from collections/requirements.yml."""
    text = COLLECTIONS_REQUIREMENTS.read_text(encoding="utf-8")
    matches = re.findall(
        r"-\s+name:\s*([A-Za-z0-9_]+\.[A-Za-z0-9_]+)\s*\n\s+version:\s*([0-9A-Za-z._-]+)",
        text,
    )
    if not matches:
        raise RuntimeError(f"no collections found in {COLLECTIONS_REQUIREMENTS}")
    return matches


def resolve_local_collections(
    collections_root: Path = LOCAL_COLLECTIONS_ROOT,
) -> list[str] | None:
    """Return relative ns/name paths if all pinned collections and deps exist locally."""
    required = read_required_collections()
    resolved: list[str] = []
    seen: set[str] = set()
    queue: list[tuple[str, str | None]] = [(name, ver) for name, ver in required]

    while queue:
        fqcn, expected_version = queue.pop(0)
        if fqcn in seen:
            continue
        namespace, name = fqcn.split(".", 1)
        rel = f"{namespace}/{name}"
        manifest_path = collections_root / rel / "MANIFEST.json"
        if not manifest_path.is_file():
            return None
        info = json.loads(manifest_path.read_text(encoding="utf-8")).get("collection_info", {})
        actual_version = str(info.get("version", ""))
        if expected_version is not None and actual_version != expected_version:
            return None
        seen.add(fqcn)
        resolved.append(rel)
        for dep_fqcn in info.get("dependencies", {}):
            if dep_fqcn not in seen:
                queue.append((str(dep_fqcn), None))

    return resolved


def install_collections(target: VmTarget) -> None:
    """Sync pinned Ansible collections from the local cache, or install from Galaxy."""
    local_rel_paths = resolve_local_collections()
    if local_rel_paths is not None:
        print(
            f"Syncing {len(local_rel_paths)} pinned Ansible collection(s) from {LOCAL_COLLECTIONS_ROOT}...",
            file=sys.stderr,
        )
        ssh_run(target, f"mkdir -p {shlex.quote(REMOTE_COLLECTIONS_ROOT)}")
        run_cmd(
            [
                "rsync",
                "-aR",
                "--chown=root:root",
                *local_rel_paths,
                f"{target.root_ssh_host}:{REMOTE_COLLECTIONS_ROOT}/",
            ],
            cwd=LOCAL_COLLECTIONS_ROOT,
        )
        return

    galaxy_cmd = (
        f"for attempt in 1 2 3; do "
        f"ansible-galaxy collection install -r {shlex.quote(REMOTE_REPO)}/collections/requirements.yml && break; "
        f'[ "$attempt" -lt 3 ] || exit 1; '
        f"sleep 10; "
        f"done"
    )
    ssh_run(target, galaxy_cmd)


def bootstrap_vm(target: VmTarget, *, snapshot: bool) -> None:
    """Install Ansible prerequisites and ConditionVirtualization=no drop-ins once."""
    ansible_version = read_ansible_pip_version()
    run_kslauncher("start", target.name, "--wait")

    dropin_cmds = "\n".join(
        f"mkdir -p /etc/systemd/system/{unit}.d\n"
        f"printf '[Unit]\\nConditionVirtualization=no\\n' "
        f"> /etc/systemd/system/{unit}.d/99-skip-in-vm.conf"
        for unit in SKIP_IN_VM_UNITS
    )
    remote_script = f"""set -euo pipefail
if [ -f /home/sean/.bashrc ] && [ ! -L /home/sean/.bashrc ]; then
    rm -f /home/sean/.bashrc
fi
dnf install -y python3-libdnf5 python3-pip git wget hostname rsync
python3 -m pip install 'ansible-core~={ansible_version}'
{dropin_cmds}
systemctl daemon-reload
mkdir -p {shlex.quote(REMOTE_REPO)}
"""
    ssh_run(target, remote_script)
    sync_repo(target)
    install_collections(target)

    if snapshot:
        run_kslauncher("snap", "create", target.name, "--snap", "bootstrapped", "--offline")


def playbook_command(playbook: str, *, tags: str | None) -> str:
    """Build the shell command that runs a playbook inside the VM."""
    # ansible-pull.service starts after dnf-makecache.service on the hosts. If
    # its timer fires during a run, it replaces metadata that a package task is
    # reading. Starting it here waits for it, and restarts its timer's countdown.
    parts = [
        "systemctl start dnf-makecache.service",
        "|| echo 'warning: dnf-makecache.service failed' >&2;",
        f"cd {shlex.quote(REMOTE_REPO)} &&",
        f"ANSIBLE_CONFIG={shlex.quote(REMOTE_REPO)}/ansible.cfg",
        f"ANSIBLE_CALLBACK_PLUGINS={shlex.quote(REMOTE_REPO)}/vms/callback_plugins",
        "ANSIBLE_CALLBACKS_ENABLED=vm_report",
        f"VM_REPORT_FILE={shlex.quote(REMOTE_REPORT)}",
        "PYTHONUNBUFFERED=True",
        "ansible-playbook --diff",
    ]
    if tags:
        parts.append(f"--tags {shlex.quote(tags)}")
    parts.append(shlex.quote(playbook))
    return " ".join(parts)


def run_logged(cmd: list[str], log_path: Path) -> int:
    """Run a command, print its output as it comes, save it, and return its exit code."""
    print(f"+ {shlex.join(cmd)}", file=sys.stderr)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with (
        log_path.open("w", encoding="utf-8") as log,
        subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        ) as process,
    ):
        assert process.stdout is not None
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            log.write(line)
    return process.returncode


def parse_report(text: str) -> list[dict[str, str | None]]:
    """Parse the JSON Lines that the vm_report callback writes."""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def format_report(entries: list[dict[str, str | None]], *, show_diffs: bool) -> str:
    """Describe the changed and failed tasks, one per line, failures last."""
    lines: list[str] = []
    for status in ("changed", "ignored", "failed"):
        for entry in entries:
            if entry["status"] != status:
                continue
            where = f"{entry['role']} : " if entry["role"] else ""
            item = f" => {entry['item']}" if entry["item"] is not None else ""
            lines.append(f"{status}: {where}{entry['task']}{item}")
            if status != "changed":
                details = [str(entry[key]) for key in ("msg", "stderr") if entry[key]]
                lines.extend(f"    {line}" for detail in details for line in detail.splitlines())
            if show_diffs and entry["diff"]:
                diff = str(entry["diff"]).strip().splitlines()
                lines.extend(f"    {line}" for line in diff[:MAX_DIFF_LINES])
                if len(diff) > MAX_DIFF_LINES:
                    lines.append(f"    ... {len(diff) - MAX_DIFF_LINES} more lines in the log")
    return "\n".join(lines)


def run_playbook_once(
    target: VmTarget,
    playbook: str,
    *,
    tags: str | None,
    log_path: Path,
    show_diffs: bool,
) -> tuple[int, list[dict[str, str | None]]]:
    """Run a playbook inside the VM; print and return what it changed or failed."""
    ssh_run(target, f"rm -f {shlex.quote(REMOTE_REPORT)}")
    returncode = run_logged(
        ["ssh", "-o", "BatchMode=yes", target.root_ssh_host, playbook_command(playbook, tags=tags)],
        log_path,
    )
    # A playbook that never started, such as one with a syntax error, may leave
    # no report.
    report = ssh_run(target, f"cat {shlex.quote(REMOTE_REPORT)} || true", capture_output=True)
    entries = parse_report(report.stdout)
    if returncode == 0 and report.stderr:
        raise RuntimeError(f"no report from the playbook run: {report.stderr.strip()}")

    summary = format_report(entries, show_diffs=show_diffs)
    counts = {
        status: sum(entry["status"] == status for entry in entries)
        for status in ("changed", "failed")
    }
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n{summary}\n")
    print(f"\n{summary}" if summary else "", file=sys.stderr)
    print(
        f"{counts['changed']} changed, {counts['failed']} failed, exit code {returncode}. "
        f"Full output: {log_path}",
        file=sys.stderr,
    )
    return returncode, entries


def apply_playbook(
    target: VmTarget,
    *,
    playbook: str,
    revert: str | None,
    do_sync: bool,
    check_idempotence: bool,
    tags: str | None,
) -> int:
    """Optionally revert, sync the working tree, and apply the host playbook."""
    if revert is not None:
        if revert == "":
            run_kslauncher("snap", "revert", target.name, "--yes")
        else:
            run_kslauncher("snap", "revert", target.name, "--snap", revert, "--yes")

    run_kslauncher("start", target.name, "--wait")
    if do_sync:
        sync_repo(target)

    stamp = datetime.now().strftime("%Y-%m-%dT%H%M%S")
    log_dir = LOG_ROOT / target.name

    returncode, _ = run_playbook_once(
        target, playbook, tags=tags, log_path=log_dir / f"{stamp}-run1.log", show_diffs=False
    )
    if returncode != 0:
        return returncode

    if check_idempotence:
        print("Running second pass to verify idempotence...", file=sys.stderr)
        returncode, entries = run_playbook_once(
            target, playbook, tags=tags, log_path=log_dir / f"{stamp}-run2.log", show_diffs=True
        )
        if returncode != 0:
            return returncode
        changed = sum(entry["status"] == "changed" for entry in entries)
        if changed != 0:
            print(f"Idempotence check failed: second run made {changed} change(s), listed above.", file=sys.stderr)
            return 1
        print("Idempotence check passed: 0 changes on second run.", file=sys.stderr)

    return 0


def build_parser(vm_names: list[str]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vm-test.py",
        description="Bootstrap homelab VMs and apply playbooks locally inside them via kslauncher.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_boot = sub.add_parser(
        "bootstrap",
        help="Install Ansible prerequisites and ConditionVirtualization=no drop-ins on a fresh VM.",
    )
    p_boot.add_argument("vm", choices=vm_names, help="Target VM name from vms/kslauncher.toml.")
    p_boot.add_argument(
        "--no-snapshot",
        action="store_true",
        help="Skip taking the offline 'bootstrapped' snapshot after bootstrap finishes.",
    )

    p_sync = sub.add_parser(
        "sync",
        help="Sync the local repository working tree into /opt/homelab-automation inside the VM.",
    )
    p_sync.add_argument("vm", choices=vm_names, help="Target VM name from vms/kslauncher.toml.")

    p_apply = sub.add_parser(
        "apply",
        help="Sync the working tree and run the VM's host playbook locally inside the VM.",
    )
    p_apply.add_argument("vm", choices=vm_names, help="Target VM name from vms/kslauncher.toml.")
    p_apply.add_argument(
        "--revert",
        nargs="?",
        const="",
        default=None,
        metavar="SNAP",
        help="Revert VM before running (defaults to latest snapshot when SNAP is omitted).",
    )
    p_apply.add_argument(
        "--no-sync",
        action="store_true",
        help="Run against /opt/homelab-automation already on the VM without syncing first.",
    )
    p_apply.add_argument(
        "--check-idempotence",
        action="store_true",
        help="Run the playbook a second time, and fail if it changes anything.",
    )
    p_apply.add_argument(
        "--playbook",
        help="Override the default host playbook from vms/kslauncher.toml.",
    )
    p_apply.add_argument("--tags", help="Optional Ansible --tags filter.")

    return parser


def main(argv: list[str] | None = None) -> int:
    targets = load_vm_targets()
    parser = build_parser(sorted(targets))
    args = parser.parse_args(argv)
    target = targets[args.vm]

    try:
        if args.command == "bootstrap":
            bootstrap_vm(target, snapshot=not args.no_snapshot)
            return 0
        if args.command == "sync":
            run_kslauncher("start", target.name, "--wait")
            sync_repo(target)
            return 0
        if args.command == "apply":
            return apply_playbook(
                target,
                playbook=args.playbook or target.playbook,
                revert=args.revert,
                do_sync=not args.no_sync,
                check_idempotence=args.check_idempotence,
                tags=args.tags,
            )
    except subprocess.CalledProcessError as exc:
        return exc.returncode or 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
