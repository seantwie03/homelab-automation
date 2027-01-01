# Homelab Test VMs

This directory manages long-lived KVM/libvirt VMs for `x1carbon18`, `desktop22`, `desktop25`, and `odroidh3plus` using [`kslauncher`](https://github.com/seantwie03/kslauncher) (invoked via `h k ...`), plus a thin runner ([`vm-test.py`](vm-test.py)) that bootstraps Ansible and runs each host's playbook locally inside its VM.

## Layout

- `kslauncher.toml` — The `homelab` VM fleet (dedicated NAT network `192.168.124.0/24`, static IPs, UEFI boot, generated SSH keys, SSH config entries). Keep this as the only `*kslauncher.toml` directly in `vms/` so `h k ...` auto-discovers it without `--fleet`.
- `hardware/kslauncher.toml` — Bare-metal rendering config that reuses the exact same `.ks.j2` templates with real `/dev/disk/by-id/...` disks, DHCP, and no test SSH keys. Render only; never pass to `kslauncher create`.
- `kickstarts/workstation-kde.ks.j2` — Shared Fedora KDE workstation template (11-subvolume btrfs layout and nested home subvolumes from [`docs/fedora-install-snapper-support.md`](../docs/fedora-install-snapper-support.md)).
- `kickstarts/odroidh3plus.ks.j2` — Shared `odroidh3plus` server template (8-subvolume btrfs root plus two-disk RAID1 `/srv` compressed at `zstd:3`).
- `stand-ins/HOST.sh` — Creates empty stand-ins for data that a host has and its playbook expects, such as `/srv/tier1` and `/srv/tier2` on `odroidh3plus`. `vm-test.py bootstrap` runs it in the VM.
- `vm-test.py` — Thin Python runner (`bootstrap`, `sync`, `apply`) built on `kslauncher`, `ssh`, and `rsync`. It runs `kslauncher setup-ssh`, so your SSH key is added when it is missing.

## Prerequisites

- `kslauncher` installed on `PATH` (`kslauncher doctor` passes).
- Fedora Everything netinst ISOs in `/var/lib/libvirt/images/isos/`:
  - `Fedora-Everything-netinst-x86_64-45-1.4.iso` (workstations)
  - `Fedora-Everything-netinst-x86_64-44-1.7.iso` (`odroidh3plus-retroarch-vm`)

## Typical Workflow

Validate the fleet config and Kickstarts without changing libvirt (redirect to a file rather than `<(...)`, since `ksvalidator` rejects named pipes):

```sh
h k validate
h k render desktop25-kde-vm > /tmp/ks.cfg && ksvalidator /tmp/ks.cfg
h k render odroidh3plus-retroarch-vm > /tmp/ks.cfg && ksvalidator /tmp/ks.cfg
rm -f /tmp/ks.cfg
```

Create a VM, take a `fresh-install` snapshot, bootstrap Ansible (plus the `ConditionVirtualization=no` drop-ins for `ansible-pull`, `dnf5-automatic`, and `ai-health-monitor`), and apply the host playbook:

```sh
h k create desktop25-kde-vm --wait
h k start desktop25-kde-vm --wait
h k snap create desktop25-kde-vm --snap fresh-install --offline

./vms/vm-test.py bootstrap desktop25-kde-vm
./vms/vm-test.py apply desktop25-kde-vm --check-idempotence
h k snap create desktop25-kde-vm --snap playbook-applied --offline
```

Iterate on role changes from the `playbook-applied` snapshot:

```sh
./vms/vm-test.py apply desktop25-kde-vm --revert playbook-applied --check-idempotence
```

Connect interactively or open the graphical console:

```sh
ssh desktop25-kde-vm        # as sean (VM-only console password: spike)
ssh desktop25-kde-vm-root   # as root (key-only; root password is locked)
h k console desktop25-kde-vm
```

## Working on a VM as Two Users

`sean` and the agent user, `dev-bot3246`, share the VMs, but each has their own SSH key, and a VM is created with only its creator's. `vm-test.py` adds the caller's key with `kslauncher setup-ssh` each time it starts a VM, also after a revert to a snapshot from before the key was added. To get access without `vm-test.py`, while the VM runs:

```sh
h k setup-ssh desktop25-kde-vm
```

If both users do that before the first snapshot, no revert takes the access away.

Take care not to revert or replace a VM that the other user is working in.

## Rendering a Bare-Metal Kickstart

Update the `disk/by-id/...` entry in `hardware/kslauncher.toml` for the target host, then render and syntax-check:

```sh
h k render desktop22 --fleet hardware/kslauncher.toml > /tmp/ks.cfg
ksvalidator /tmp/ks.cfg
```
