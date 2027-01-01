# Libvirt (KVM/QEMU)

Sets up libvirt's system instance, `qemu:///system`, for virtual machines:

- Fedora's `@virtualization` group, which brings libvirt, QEMU, `virt-install`, and `virt-manager`.
- The sockets of libvirt's modular daemons, such as `virtqemud.socket`, enabled and started. Each daemon starts when a client first connects. The older monolithic `libvirtd` conflicts with them and stays disabled.
- The user in the `user` variable joins the `libvirt` group, which can manage `qemu:///system` without a password.
- Three storage pools, running and started at boot: `default` for `/var/lib/libvirt/images`, `isos` for `/var/lib/libvirt/images/isos`, and `boot-scratch` for `/var/lib/libvirt/boot`, where `virt-install --location` puts an installer's kernel.
- polkit rules for storage, described below.
- A hook that refuses to start a VM that reaches into the host, described below.
- Two firewalld policies that keep VMs off the home network, described below.
- `start-latest-snapshot`, described below.

## Role Variables

- `user`: the user who joins the `libvirt` group, and the only one in it who can define storage pools.
- `libvirt_windows_guests`: whether the host runs Windows virtual machines. `false` by default.

## The hook

libvirt runs `/etc/libvirt/hooks/qemu` as root before each VM starts, with the VM's whole definition, whichever user or tool made it. That includes a definition that comes back with a reverted snapshot. If the hook fails, libvirt does not start the VM and shows the hook's reason. It refuses a VM with:

- **A disk that is not an image file in `/var/lib/libvirt/images`**, or that is based on a file outside it. The virtio-win ISO is the only exception. An ISO in another directory has to be moved to the `isos` pool.
- **A shared host directory.**
- **A host device**, such as USB, PCI, a serial port, an input device, or the TPM.
- **A host file or socket by another way:** a serial port or log that writes to a file, memory from a file, or a socket that is not libvirt's own.
- **A kernel, initrd, or firmware from an unexpected place.** They may be in `/var/lib/libvirt/images`, `/var/lib/libvirt/boot`, `/var/lib/libvirt/qemu/nvram`, or `/usr/share`.
- **Raw QEMU options**, or an emulator other than `/usr/bin/qemu-*`.

It guards against mistakes by whoever is in the `libvirt` group, such as a coding agent, not against malice. It applies to every VM on the host. It does not see a device that is attached to a VM that is already running, or a storage pool, which polkit covers.

virtqemud looks for hook scripts only when it starts, so the role restarts it after a change. Running VMs keep running.

The role gives the hook the SELinux type `bin_t`. Fedora's policy does not let virtqemud run a file with the default type, `virt_hook_t`, and its boolean `virt_hooks_unconfined` only covers virtnetworkd. The hook would still run, because `virtqemud_t` is permissive in Fedora 44 and 45, but each run logs denials. If Fedora ends that, no VM could start.

## Storage and polkit

`access_drivers` in `/etc/libvirt/virtstoraged.conf` makes the storage daemon ask polkit about each call. `/etc/polkit-1/rules.d/60-libvirt-storage.rules` allows the user in the `user` variable everything, as without polkit. Others in the `libvirt` group can use the existing pools, and create and delete disks in them, but not define, change, or delete a pool: one can be any directory of the host, so it would give access to files there. The other daemons do not ask polkit, so VMs, snapshots, and networks are not affected.

If managing storage fails with `access denied`, see whether that rule file is there, and `journalctl -u polkit` for errors in it. To turn polkit off again, as root, until the next playbook run:

```sh
sudo sed -i 's/^access_drivers/#&/' /etc/libvirt/virtstoraged.conf
sudo systemctl restart virtstoraged
```

## What VMs can reach

VMs run things that nobody has reviewed, such as an agent's changes, so two firewalld policies in `/etc/firewalld/policies/` limit what they reach. They apply to every libvirt network, since libvirt puts each network's bridge in firewalld's `libvirt` zone.

- `libvirt-to-private.xml` rejects connections to private addresses, which are the home network and other libvirt networks, and to Tailscale's range.
- `libvirt-to-host-ssh.xml` rejects SSH to the host. The zone itself already rejects everything else on the host except ping, DHCP, DNS, and TFTP.

VMs still reach the internet and other VMs on the same network, and the host still reaches the VMs. A role that needs a server at home, such as `network_storage`, is tested with a stand-in server in the VM.

They guard against mistakes, not malice: whoever is in the `libvirt` group can define a network that firewalld does not see as libvirt's.

Each time firewalld reloads, it takes the bridges out of the zone. libvirt puts them back at once if `virtnetworkd` is running, and otherwise when it next starts. The role's handler takes care of that. If VMs have no network after a reload by hand, run `virsh -c qemu:///system net-list`.

To let VMs reach private networks again until firewalld next reloads, such as for a test, remove the zone from the policy:

```sh
sudo firewall-cmd --policy=libvirt-to-private --remove-ingress-zone=libvirt
```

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
