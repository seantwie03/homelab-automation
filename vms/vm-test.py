#!/usr/bin/env python3
"""Thin homelab VM bootstrap and playbook runner built on kslauncher."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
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

KEY_INSTALL_ATTEMPTS = 10
KEY_INSTALL_INTERVAL = 3.0

RSYNC_EXCLUDES = (
    "/homelab-vm-spike/",
    "/.pytest_cache/",
    "/.ruff_cache/",
    "__pycache__/",
)


@dataclass(frozen=True, slots=True)
class VmTarget:
    """Resolved VM entry from vms/kslauncher.toml."""

    name: str
    host_name: str
    playbook: str
    ssh_users: tuple[str, ...]
    user_password: str

    @property
    def root_ssh_host(self) -> str:
        return f"{self.name}-root"


def load_vm_targets(config_path: Path = FLEET_CONFIG) -> dict[str, VmTarget]:
    """Load VM names and playbook mappings from vms/kslauncher.toml."""
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    defaults = data.get("defaults", {})
    default_vars = defaults.get("vars", {})
    raw_vms = data.get("vms", {})
    targets: dict[str, VmTarget] = {}
    for vm_name, vm_cfg in raw_vms.items():
        merged_vars = {**default_vars, **vm_cfg.get("vars", {})}
        host_name = str(merged_vars.get("host_name", vm_name))
        playbook = str(merged_vars.get("playbook", f"{host_name}.yml"))
        targets[vm_name] = VmTarget(
            name=vm_name,
            host_name=host_name,
            playbook=playbook,
            ssh_users=tuple(vm_cfg.get("ssh_users", defaults.get("ssh_users", ()))),
            user_password=str(merged_vars["user_password"]),
        )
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


def can_ssh_as_root(target: VmTarget) -> bool:
    """Return whether the caller's key logs in to the VM as root."""
    probe = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", target.root_ssh_host, "true"],
        capture_output=True,
        check=False,
    )
    return probe.returncode == 0


def read_ssh_settings(host: str) -> dict[str, str]:
    """Return the settings that ssh uses for HOST, by lowercase name."""
    result = subprocess.run(["ssh", "-G", host], text=True, capture_output=True, check=True)
    return dict(line.split(" ", 1) for line in result.stdout.splitlines() if " " in line)


def install_ssh_key(target: VmTarget) -> None:
    """Add the caller's public key to the VM's SSH users, with the VM-only password."""
    settings = read_ssh_settings(target.name)
    public_key = Path(f"{settings['identityfile']}.pub").expanduser().read_text(encoding="utf-8").strip()
    # A VM that another user rebuilt has a new host key.
    subprocess.run(
        ["ssh-keygen", "-R", settings["hostname"], "-f", settings["userknownhostsfile"]],
        capture_output=True,
        check=False,
    )

    script = f"""set -eu
for user in {shlex.join(target.ssh_users)}; do
    dir=$(getent passwd "$user" | cut -d: -f6)/.ssh
    install -d -m 0700 -o "$user" -g "$user" "$dir"
    touch "$dir/authorized_keys"
    grep -qxF {shlex.quote(public_key)} "$dir/authorized_keys" ||
        printf '%s\\n' {shlex.quote(public_key)} >>"$dir/authorized_keys"
    chown "$user:$user" "$dir/authorized_keys"
    chmod 0600 "$dir/authorized_keys"
    restorecon -R "$dir"
done
"""
    with tempfile.TemporaryDirectory() as tmp:
        askpass = Path(tmp) / "askpass"
        askpass.write_text("#!/bin/sh\nprintf '%s\\n' \"$VM_USER_PASSWORD\"\n", encoding="utf-8")
        askpass.chmod(0o700)
        cmd = [
            "ssh",
            "-o",
            "PubkeyAuthentication=no",
            "-o",
            "NumberOfPasswordPrompts=1",
            target.name,
            f"sudo -k -S -p '' sh -c {shlex.quote(script)}",
        ]
        env = os.environ | {
            "SSH_ASKPASS": str(askpass),
            "SSH_ASKPASS_REQUIRE": "force",
            "VM_USER_PASSWORD": target.user_password,
        }
        # Until the VM has finished booting, only root can log in.
        for attempt in range(1, KEY_INSTALL_ATTEMPTS + 1):
            result = subprocess.run(
                cmd,
                env=env,
                input=f"{target.user_password}\n",
                text=True,
                capture_output=True,
                check=False,
            )
            if result.returncode == 0:
                return
            if attempt < KEY_INSTALL_ATTEMPTS:
                time.sleep(KEY_INSTALL_INTERVAL)
    raise RuntimeError(f"could not install an SSH key in {target.name}: {result.stderr.strip()}")


def start_vm(target: VmTarget) -> None:
    """Start the VM, and make sure that the caller can log in to it as root.

    Each user who works on a VM has their own key. The VM lacks it if another
    user created the VM, or after a revert to a snapshot from before the key
    was installed.
    """
    run_kslauncher("start", target.name, "--wait")
    if can_ssh_as_root(target):
        return
    print(f"Installing this user's SSH key in {target.name}...", file=sys.stderr)
    # For a VM that exists, this only writes the caller's key and SSH config.
    run_kslauncher("create", target.name)
    install_ssh_key(target)
    if not can_ssh_as_root(target):
        raise RuntimeError(f"cannot log in to {target.root_ssh_host} with the installed SSH key")


def sync_repo(target: VmTarget) -> None:
    """Sync the local working tree into /opt/homelab-automation inside the VM."""
    cmd = [
        "rsync",
        "-a",
        "--delete",
        "--chown=root:wheel",
    ]
    for pattern in RSYNC_EXCLUDES:
        cmd.extend(["--exclude", pattern])
    cmd.extend([f"{REPO_ROOT}/", f"{target.root_ssh_host}:{REMOTE_REPO}/"])
    run_cmd(cmd)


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
    start_vm(target)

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


def run_playbook_once(
    target: VmTarget,
    playbook: str,
    *,
    tags: str | None,
    json_output: bool,
) -> subprocess.CompletedProcess[str]:
    """Run ansible-playbook locally inside the VM."""
    parts = [
        "cd",
        shlex.quote(REMOTE_REPO),
        "&&",
        f"ANSIBLE_CONFIG={shlex.quote(REMOTE_REPO)}/ansible.cfg",
        "PYTHONUNBUFFERED=True",
    ]
    if json_output:
        parts.append("ANSIBLE_STDOUT_CALLBACK=json")
    parts.extend(["ansible-playbook", "--diff"])
    if tags:
        parts.extend(["--tags", shlex.quote(tags)])
    parts.append(shlex.quote(playbook))
    return ssh_run(target, " ".join(parts), capture_output=json_output)


def parse_json_changed_count(stdout: str) -> int:
    """Extract total changed tasks from Ansible JSON callback output."""
    start = stdout.find("{")
    if start == -1:
        raise RuntimeError("Ansible JSON callback output did not contain a JSON object")
    payload = json.loads(stdout[start:])
    stats = payload.get("stats", {})
    return sum(int(host_stats.get("changed", 0)) for host_stats in stats.values())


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

    start_vm(target)
    if do_sync:
        sync_repo(target)

    run_playbook_once(target, playbook, tags=tags, json_output=False)

    if check_idempotence:
        print("Running second pass to verify idempotence...", file=sys.stderr)
        second = run_playbook_once(target, playbook, tags=tags, json_output=True)
        changed = parse_json_changed_count(second.stdout)
        if changed != 0:
            print(f"Idempotence check failed: second run reported {changed} change(s).", file=sys.stderr)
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
        help="Run the playbook a second time with JSON output and fail if changed > 0.",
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
            start_vm(target)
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
    except RuntimeError as exc:
        print(f"vm-test.py: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
