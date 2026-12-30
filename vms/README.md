# Homelab Test VMs

This directory manages long-lived KVM/libvirt VMs for `x1carbon18`, `desktop22`, `desktop25`, and `odroidh3plus` using [`kslauncher`](https://github.com/seantwie03/kslauncher) (invoked via `h k ...`), plus a thin runner ([`vm-test.py`](vm-test.py)) that bootstraps Ansible and runs each host's playbook locally inside its VM.

## Layout

- `kslauncher.toml` — The `homelab` VM fleet (dedicated NAT network `192.168.124.0/24`, static IPs, UEFI boot, generated SSH keys, SSH config entries). Keep this as the only `*kslauncher.toml` directly in `vms/` so `h k ...` auto-discovers it without `--fleet`.
- `hardware/kslauncher.toml` — Bare-metal rendering config that reuses the exact same `.ks.j2` templates with real `/dev/disk/by-id/...` disks, DHCP, and no test SSH keys. Render only; never pass to `kslauncher create`.
- `kickstarts/workstation-kde.ks.j2` — Shared Fedora KDE workstation template (11-subvolume btrfs layout and nested home subvolumes from [`docs/fedora-install-snapper-support.md`](../docs/fedora-install-snapper-support.md)).
- `kickstarts/odroidh3plus.ks.j2` — Shared `odroidh3plus` server template (8-subvolume btrfs root plus two-disk RAID1 `/srv` compressed at `zstd:3`).
- `vm-test.py` — Thin Python runner (`bootstrap`, `sync`, `apply`) built on `kslauncher`, `ssh`, and `rsync`.
- `callback_plugins/vm_report.py` — Ansible callback that records each changed and failed task, for the runner's summaries.
- `tests/` — Tests for the runner's own logic. They need no VM: `python3 -B -m unittest discover -s vms/tests`.

## Prerequisites

- `kslauncher` installed on `PATH` (`kslauncher doctor` passes).
- Fedora Everything netinst ISOs in `/var/lib/libvirt/images/isos/`:
  - `Fedora-Everything-netinst-x86_64-45-1.4.iso` (workstations)
  - `Fedora-Everything-netinst-x86_64-44-1.7.iso` (`odroidh3plus-vm`)

## Typical Workflow

Validate the fleet config and Kickstarts without changing libvirt (redirect to a file rather than `<(...)`, since `ksvalidator` rejects named pipes):

```sh
h k validate
h k render x1carbon18-kde-vm > /tmp/ks.cfg && ksvalidator /tmp/ks.cfg
h k render odroidh3plus-vm > /tmp/ks.cfg && ksvalidator /tmp/ks.cfg
rm -f /tmp/ks.cfg
```

Create a VM, take a `fresh-install` snapshot, bootstrap Ansible (plus the `ConditionVirtualization=no` drop-ins for `ansible-pull`, `dnf5-automatic`, and `ai-health-monitor`), and apply the host playbook:

```sh
h k create x1carbon18-kde-vm --wait
h k start x1carbon18-kde-vm --wait
h k snap create x1carbon18-kde-vm --snap fresh-install --offline

./vms/vm-test.py bootstrap x1carbon18-kde-vm
./vms/vm-test.py apply x1carbon18-kde-vm --check-idempotence
h k snap create x1carbon18-kde-vm --snap playbook-applied --offline
```

Iterate on role changes from the `playbook-applied` snapshot:

```sh
./vms/vm-test.py apply x1carbon18-kde-vm --revert playbook-applied --check-idempotence
```

`apply` sends the repository's tracked files, plus untracked files that Git does not ignore. The VM keeps its own ignored files, such as the `machine-specific.conf` links that roles create, as a host does when it pulls.

Each run ends with a list of the tasks that changed or failed, and saves its full output under `~/.local/state/homelab-vms/<vm>/`. With `--check-idempotence`, the second run's list includes diffs, and `apply` fails if that run changes anything.

Connect interactively or open the graphical console:

```sh
ssh x1carbon18-kde-vm        # as sean (VM-only console password: spike)
ssh x1carbon18-kde-vm-root   # as root (key-only; root password is locked)
h k console x1carbon18-kde-vm
```

## Rendering a Bare-Metal Kickstart

Update the `disk/by-id/...` entry in `hardware/kslauncher.toml` for the target host, then render and syntax-check:

```sh
h k render desktop22 --fleet hardware/kslauncher.toml > /tmp/ks.cfg
ksvalidator /tmp/ks.cfg
```
