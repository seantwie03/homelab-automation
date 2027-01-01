# libvirt Role - Monitoring

## Service Model

libvirt runs as modular, socket-activated daemons, such as `virtqemud` and `virtnetworkd`, which start when a client first connects. An inactive daemon service is normal; its socket should be active. `libvirtd.service` stays disabled.

```sh
systemctl list-units 'virt*.socket' 'virt*.service' --all
systemctl is-enabled libvirtd.service
virsh --readonly -c qemu:///system version
```

Use `--readonly` for every `virsh` check. A read-only connection uses the daemons' read-only sockets, which any local user can query without sudo or polkit authentication, and it cannot change guests, networks, or pools.

Expected:

- `virsh` connects successfully.
- `virtqemud.socket`, `virtnetworkd.socket`, and `virtstoraged.socket` are active.
- `libvirtd.service` is `disabled`.
- No modular daemon is failed.

## Networks, Pools, And Guests

```sh
virsh --readonly -c qemu:///system net-list --all
virsh --readonly -c qemu:///system pool-list --all --details
virsh --readonly -c qemu:///system list --all
```

Expected: the `default`, `isos`, and `boot-scratch` pools are running and autostart. Report other inactive resources only when they are expected to autostart or currently serve a guest. Confirm storage pools have sufficient free space.

```sh
lsattr -d /var/lib/libvirt/images
```

Expected: on btrfs, a `C`, since the role turns copy-on-write off for VM disks.

## What VMs Can Reach

```sh
firewall-cmd --get-active-policies
firewall-cmd --get-active-zones
```

Expected: `libvirt-to-private` and `libvirt-to-host-ssh` are active, both with the ingress zone `libvirt`, and the bridge of each active network, such as `virbr0`, is in the zone `libvirt`. A bridge that is missing there has lost its zone in a firewalld reload: see "What VMs can reach" in the README.

## Hook

```sh
sudo ls -lZ /etc/libvirt/hooks/qemu
```

Expected: root owns it, it is executable, and its type is `bin_t`. With Fedora's default type, `virt_hook_t`, SELinux logs a denial each time the hook runs, and the desktop shows an SELinux alert. A VM that does not start with `refuses to start` in the error was stopped by it: see "The hook" in the README.

## Failures

```sh
systemctl --failed --no-pager | grep -E 'libvirt|virt'
journalctl -b -p warning --no-pager | grep -E 'libvirt|virtqemu|qemu'
```

Guest shutdowns and inactive daemon services can be normal. Prioritize connection failures, failed units, missing storage, permission errors, and repeated QEMU crashes.
