# Homelab Test VMs

This directory manages long-lived KVM/libvirt VMs for `x1carbon18`, `desktop22`, `desktop25`, and `odroidh3plus` using [`kslauncher`](https://github.com/seantwie03/kslauncher) (invoked via `h k ...`), plus a thin runner ([`vm-test.py`](vm-test.py)) that bootstraps Ansible and runs each host's playbook locally inside its VM.

## Layout

- `kslauncher.toml` — The `homelab` VM fleet (dedicated NAT network `192.168.124.0/24`, static IPs, UEFI boot with Secure Boot on except in `odroidh3plus-retroarch-vm`, generated SSH keys, SSH config entries). The VMs reach the internet, but not the home network, the tailnet, or this host's SSH, by the `libvirt` role's firewalld policies. Keep this as the only `*kslauncher.toml` directly in `vms/` so `h k ...` auto-discovers it without `--fleet`.
- `hardware/kslauncher.toml` — Bare-metal rendering config that reuses the exact same `.ks.j2` templates with real `/dev/disk/by-id/...` disks, DHCP, and no test SSH keys. Render only; never pass to `kslauncher create`.
- `kickstarts/workstation-kde.ks.j2` — Shared Fedora KDE workstation template (11-subvolume btrfs layout and nested home subvolumes from [`docs/fedora-install-snapper-support.md`](../docs/fedora-install-snapper-support.md)).
- `kickstarts/odroidh3plus.ks.j2` — Shared `odroidh3plus` server template (8-subvolume btrfs root plus two-disk RAID1 `/srv` compressed at `zstd:3`).
- `stand-ins/HOST.sh` — Creates empty stand-ins for data that a host has and its playbook expects, such as `/srv/tier1` and `/srv/tier2` on `odroidh3plus`. `vm-test.py bootstrap` runs it in the VM. On `odroidh3plus`, it also turns off the login on tty1, which would start ES-DE. The workstations' scripts are links to `nfs-server.sh`, which makes the VM its own NFS server in place of `odroidh3plus`. In a VM that was bootstrapped without it, run it once as root.
- `vm-test.py` — The command that prepares VMs and runs playbooks in them. Its code is in `vm_runner.py`, built on `kslauncher`, `ssh`, and `rsync`. It runs `kslauncher setup-ssh`, so your SSH key is added when it is missing.
- `../callback_plugins/run_report.py` — An Ansible plugin with which `vm-test.py` learns which tasks changed something or failed. It writes the whole result of each task to `/root/run-report.jsonl` in the VM, as JSON Lines.
- `tests/` — Unit tests of that code. They need no VM. Their settings, and those of the format, lint, and type checks, are in `pyproject.toml`, `uv.lock`, and `mise.toml` at the top of the repository, and cover all of its Python code.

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
# As the other user, before the first snapshot, so that no revert takes the access away
h k setup-ssh desktop25-kde-vm
h k snap create desktop25-kde-vm --snap fresh-install --offline

./vms/vm-test.py bootstrap desktop25-kde-vm
./vms/vm-test.py apply desktop25-kde-vm --check-idempotence
h k snap create desktop25-kde-vm --snap playbook-applied --offline
```

While you work on a role, run only that role, in the VM as it is:

```sh
./vms/vm-test.py apply desktop25-kde-vm --role agent_user
```

Before you finish, run the whole playbook twice, from the `playbook-applied` snapshot:

```sh
./vms/vm-test.py apply desktop25-kde-vm --revert playbook-applied --check-idempotence
```

Connect interactively or open the graphical console:

```sh
ssh desktop25-kde-vm        # as sean (VM-only console password: spike)
ssh desktop25-kde-vm-root   # as root (key-only; root password is locked)
h k console desktop25-kde-vm
```

## Running Playbooks

`vm-test.py apply` copies the working tree to `/opt/homelab-automation` in the VM, and runs the host's playbook there. `vm-test.py apply --help` lists all options.

- **What is copied:** the files that a pull would bring, and new files that Git does not ignore. Files that you deleted are deleted in the VM too. The VM keeps its own ignored files, such as Kitty's `machine-specific.conf`.
- **What is printed:** each task that changed something or failed, with the error. A second run also shows what changed in the files. `rescued` marks a failure that the playbook handled. `--verbose` shows each command and all output instead.
- **Logs:** each run's full output is in `~/.local/state/homelab-vms/VM/`, and nothing deletes old ones.
- **`--role NAME`** runs one role, and can be repeated. The role gets the playbook's variables and its own, and its dependencies run too, as does `core`, which sets facts that other roles use. It also works for a role that the host's playbook lacks. Other roles do not run, so a role that silently relies on one can pass alone and fail on a new host, or the reverse. Only the whole playbook shows that.
- **`--pre-tasks`** runs only the playbook's `pre_tasks`, such as temporary cleanup tasks.
- **Exit status:** 0 for success, 1 for bad input, 2 for wrong arguments or a missing program, and 3 if a command or playbook failed or a second run changed something.

## Capability Tests

`vm-test.py test` copies the working tree, lists failed systemd units, and runs `h test` as `sean` in the VM, which is also how the tests run on a real host. `apply --test` does the same after applying.

```sh
./vms/vm-test.py test desktop25-kde-vm
./vms/vm-test.py test desktop25-kde-vm -k podman
```

- **Arguments:** everything after the VM's name goes to pytest.
- **`h` comes from the last `apply`,** and the tests from the working tree. After changing `h` itself, apply the `ansible_pull` role first.
- **`sudo`:** before the tests, the runner lets `sean` use `sudo` in the VM without a password, since nobody can type it there.
- **Exit status:** 3 if a test or a systemd unit failed.

## Testing ES-DE

ES-DE does not start in `odroidh3plus-retroarch-vm`, because it keeps both of the VM's processors busy. To start it, allow the login on tty1 again, as root in the VM, and open the graphical console:

```sh
rm /etc/systemd/system/getty@tty1.service.d/99-skip-in-vm.conf
systemctl daemon-reload
systemctl start getty@tty1
```

## Changing vm-test.py

Run the checks after each change, as in `kslauncher`, from anywhere in the repository. `vm-test.py` itself needs no environment:

```sh
mise run check
```

The code follows `kslauncher`'s conventions: complete type annotations without `Any`, typed errors with fixed exit codes, and external commands only through the `Runner` that each function gets, so that tests can replace it. Only tests marked `real_commands` run real programs, on temporary files. A new behavior needs a test.

## Working on a VM as Two Users

`sean` and the agent user, `dev-bot3246`, share the VMs, but each has their own SSH key, and a VM is created with only its creator's. `vm-test.py` adds the caller's key with `kslauncher setup-ssh` each time it starts a VM, also after a revert to a snapshot from before the key was added. To get access without `vm-test.py`, while the VM runs:

```sh
h k setup-ssh desktop25-kde-vm
```

Do that as both users before the first snapshot, `fresh-install`. Then no revert takes the access away, and `bootstrapped`, which `vm-test.py bootstrap` takes by itself, has both keys too.

Take care not to revert or replace a VM that the other user is working in.

## Rendering a Bare-Metal Kickstart

Update the `disk/by-id/...` entry in `hardware/kslauncher.toml` for the target host, then render and syntax-check:

```sh
h k render desktop22 --fleet hardware/kslauncher.toml > /tmp/ks.cfg
ksvalidator /tmp/ks.cfg
```
