# libvirt Role - Monitoring

## Service Model

libvirt runs as modular, socket-activated daemons, such as `virtqemud` and `virtnetworkd`, which start when a client first connects. An inactive daemon service is normal; its socket should be active. `libvirtd.service` stays disabled.

```sh
systemctl list-units 'virt*.socket' 'virt*.service' --all
virsh --readonly -c qemu:///system version
```

Use `--readonly` for every `virsh` check. A read-only connection uses `libvirt-sock-ro`, which any local user can query without sudo or polkit authentication, and it cannot change guests, networks, or pools.

Expected:

- `virsh` connects successfully.
- `virtqemud.socket`, `virtnetworkd.socket`, and `virtstoraged.socket` are active.
- No modular daemon is failed.

## Networks, Pools, And Guests

```sh
virsh --readonly -c qemu:///system net-list --all
virsh --readonly -c qemu:///system pool-list --all --details
virsh --readonly -c qemu:///system list --all
```

Expected: the `default` network is active; the `default` and `isos` pools are running and autostart, at `/var/lib/libvirt/images` and `/var/lib/libvirt/images/isos`. Report inactive resources only when they are expected to autostart or currently serve a guest. Confirm pools have sufficient free space.

## Access And Storage

```sh
id -nG sean | tr ' ' '\n' | grep -x libvirt
virsh -c qemu:///system list --all
lsattr -d /var/lib/libvirt/images
ls -ldZ /var/lib/libvirt/images /var/lib/libvirt/images/isos
```

Expected: `sean` is in `libvirt` and, after logging in again since joining, runs the read-write `virsh` without a password prompt. `lsattr` shows `C` for `/var/lib/libvirt/images`. `isos` is `root wheel` with mode `drwxrwxr-x`, and both directories carry `virt_image_t`.

## Failures

```sh
systemctl --failed --no-pager | grep -E 'libvirt|virt'
journalctl -b -p warning --no-pager | grep -E 'libvirt|virtqemu|qemu'
```

Guest shutdowns and inactive sockets can be normal. Prioritize connection failures, failed units, missing storage, permission errors, and repeated QEMU crashes.
