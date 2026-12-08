# Libvirt (KVM/QEMU)

Sets up libvirt's system instance, `qemu:///system`, for virtual machines. libvirt, QEMU, and their tools come from the image; the role adds who manages virtual machines, where their ISOs go, the storage pools that list them, virt-manager, and `start-latest-snapshot`.

## What the image provides

`images/scripts/virtualization.sh`, which every image runs, installs:

- `libvirt-daemon-kvm`, which brings QEMU with KVM, OVMF's UEFI and Secure Boot firmware, swtpm for virtual TPMs, QEMU's SPICE support, and `virsh`, and `libvirt-daemon-config-network`, the `default` NAT network. Fedora's presets enable the sockets of libvirt's modular daemons, such as `virtqemud.socket` and `virtnetworkd.socket`, so each daemon starts when a client first connects. The older monolithic `libvirtd` stays disabled; it conflicts with them.
- `virt-install`, which `rhel-lab` runs as root with `--location` and `--initrd-inject`, so it must run on the host rather than in virt-manager's sandbox.
- `python3-libvirt`, for `start-latest-snapshot`, and `python3-lxml`, which `community.libvirt`'s modules also need.
- `xorriso`, which imgman uses with QEMU to install its test VMs.

The packages' directories under `/var`, such as `/var/lib/libvirt/qemu` and `/var/log/libvirt`, are created at boot by `systemd-tmpfiles`, from `/usr/lib/tmpfiles.d/virtualization-var.conf`, with the owners and modes the packages gave them. The same file turns off copy-on-write for `/var/lib/libvirt/images` while it is empty: btrfs would otherwise fragment VM disks as guests write to them. Files created there afterwards inherit the attribute, so they also lose btrfs checksums and compression, and a scrub cannot detect corruption in them.

## What the role configures

- `user` joins the `libvirt` group, which libvirt's polkit rule lets manage `qemu:///system` without a password. systemd-sysusers creates the group at boot.
- `/var/lib/libvirt/images/isos`, owned by `root:wheel` with mode `0775`, for installer ISOs.
- Two storage pools, `default` for `/var/lib/libvirt/images` and `isos`, each started and set to start at boot.
- virt-manager, as virt-manager.org's Flatpak, `org.virt_manager.virt-manager`, on graphical systems. It reaches the host's libvirt through `/run/libvirt`.
- `/usr/local/bin/start-latest-snapshot`, described below.

## ISOs

The system instance runs QEMU as the `qemu` user, which cannot read files in a home directory, and virt-manager's Flatpak cannot browse `/var/lib/libvirt` at all. So installer ISOs go in `/var/lib/libvirt/images/isos`, which members of `wheel` can write without sudo, and virt-manager lists them in the `isos` pool:

```sh
cp ~/Downloads/rhel-10.0-x86_64-dvd.iso /var/lib/libvirt/images/isos/
```

## Snapshots

virt-manager's snapshot dialog makes external snapshots by default: each writes an overlay file beside every disk with a file, and, for a running guest, a file of the guest's memory, which virt-manager puts in the directory of the guest's first disk with a file unless told otherwise. The dialog shows that path only for a running guest. Attach a guest's ISO after its hard disks, as `rhel-lab` does, so memory files land beside the OS disk in the `default` pool rather than in `isos/`. Each revert still adds a small overlay beside the ISO, in `isos/`: libvirt includes a read-only ISO in snapshots and reverts, and marking its disk `snapshot='no'` does not last, because libvirt drops the setting from a read-only disk's saved definition.

## virt-install

The image's `virt-install` is on `PATH` and runs unconfined, as `rhel-lab` needs: its `create_vms.yml` runs `virt-install --location` on an ISO in `isos/` and injects a kickstart with `--initrd-inject`. virt-manager's Flatpak also bundles `virt-install`, but it runs in the sandbox, which cannot read `/var/lib/libvirt` or files outside the folders the Flatpak may use.

## start-latest-snapshot

Installs `/usr/local/bin/start-latest-snapshot`, which reverts libvirt domains on `qemu:///system` to their newest snapshot (by creation time) and leaves them running. **Changes made since that snapshot are discarded.**

```sh
# Show which snapshot each domain would be reverted to without changing anything
start-latest-snapshot --dry-run DOMAIN [DOMAIN ...]
start-latest-snapshot --dry-run --all

# Revert and start
start-latest-snapshot DOMAIN [DOMAIN ...]
start-latest-snapshot --all
```

The script is written in Python and uses the libvirt bindings from `python3-libvirt`, from the image. Members of the `libvirt` group can run it without sudo. The last line of output summarizes which domains succeeded and failed. Exit status is `0` when every domain succeeds, `1` when any domain fails, and `2` for usage errors.

## Image requirements

The packages that `images/scripts/virtualization.sh` installs, listed above.

## Standard Fedora

The role works on a standard Fedora install with those packages installed, such as through the `@virtualization` group. There, copy-on-write stays on for `/var/lib/libvirt/images` unless set by hand with `chattr +C` while the directory is empty.
