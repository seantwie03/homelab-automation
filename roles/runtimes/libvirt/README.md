# Libvirt (KVM/QEMU)

Sets up libvirt's system instance, `qemu:///system`, for virtual machines:

- Fedora's `@virtualization` group, which brings libvirt, QEMU, `virt-install`, and `virt-manager`.
- The sockets of libvirt's modular daemons, such as `virtqemud.socket`, enabled and started. Each daemon starts when a client first connects. The older monolithic `libvirtd` conflicts with them and stays disabled.
- The user in the `user` variable joins the `libvirt` group, which can manage `qemu:///system` without a password.
- Two storage pools, running and started at boot: `default` for `/var/lib/libvirt/images`, and `isos` for `/var/lib/libvirt/images/isos`.
- `start-latest-snapshot`, described below.

## Role Variables

- `user`: the user who joins the `libvirt` group.
- `libvirt_windows_guests`: whether the host runs Windows virtual machines. `false` by default.

## ISOs

QEMU runs as the `qemu` user, which cannot read files in a home directory, so installer ISOs go in `/var/lib/libvirt/images/isos`. Members of `wheel` can write there without sudo, and `virt-manager` lists the files in the `isos` pool.

## Copy-on-write

On btrfs, copy-on-write fragments a VM's disk as the guest writes to it, so the role turns it off for `/var/lib/libvirt/images`. Files created there afterwards inherit the setting; existing disks keep copy-on-write until they are recreated. btrfs keeps no checksums for these disks and does not compress them, so a scrub cannot find corruption in them.

## Windows virtual machines

Windows has no drivers for the virtio disks and network cards that perform best under KVM. To install them, set the variable in the host's playbook, then run the playbook:

```yaml
  vars:
    libvirt_windows_guests: true
```

The role then adds the `virtio-win` project's `stable` repository and installs its drivers as an ISO, `/usr/share/virtio-win/virtio-win.iso`. Attach it to the virtual machine as a second CD drive, so that the Windows installer can load the disk driver from it.

Upstream does not sign these packages, so `dnf` cannot check them, and the only protection is the HTTPS connection to Fedora's server. While the variable is `true`, updates to the drivers arrive unsigned too. Setting it back to `false` removes the drivers and the repository.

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

The script is written in Python and uses the libvirt bindings from `python3-libvirt`, which `virt-manager` requires. Members of the `libvirt` group can run it without sudo. The last line of output summarizes which domains succeeded and failed. Exit status is `0` when every domain succeeds, `1` when any domain fails, and `2` for usage errors.
