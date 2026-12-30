# BTRFS Ansible Role

This role configures automated maintenance and local snapshotting for BTRFS filesystems. It handles five responsibilities:

1.  **Scrub:** Scrubs every btrfs file system monthly with btrfsmaintenance.
2.  **Snapshots with btrbk:** Snapshots `/home`, `/srv/s`, and `/srv/u` hourly.
3.  **System Snapshots:** Configures Snapper's `root` configuration, whose snapshots the `ansible_pull` and `dnf_automatic` roles take around each run, and installs Btrfs Assistant.
4.  **Bootable Snapshots:** Builds grub-btrfs, which adds Snapper's snapshots to the GRUB menu.
5.  **Subvolumes:** Creates and mounts the subvolumes for source code, `/srv/s`, and org files, `/srv/u`.

The role expects the btrfs layout from [`docs/fedora-install-snapper-support.md`](../../../docs/fedora-install-snapper-support.md): a `root` subvolume at `/`, with `/home`, `/opt`, `/var/log`, and the other directories that must survive a rollback in subvolumes of their own.

## 1. Scrub

`btrfs-scrub.timer` runs btrfsmaintenance's scrub monthly. A scrub reads all data and metadata and checks them against their checksums, so it finds silent corruption. It repairs what has a second copy and reports the rest: on a single device, btrfs keeps metadata twice (`DUP`) and data once.

The role installs `btrfsmaintenance` and sets `BTRFS_SCRUB_MOUNTPOINTS="auto"` in `/etc/sysconfig/btrfsmaintenance`, which scrubs each btrfs file system once, through its first mount. A scrub through any mount covers the whole file system, so the logs say `Running scrub on /` for a scrub of everything, `/home` included.

The role schedules no balance and no btrfs trim, and sets `BTRFS_BALANCE_PERIOD` and `BTRFS_TRIM_PERIOD` to `none` to match:

- **Trim:** `/` is mounted with `discard=async`, which tells the SSD about freed blocks as they are freed, and Fedora's `fstrim.timer`, which the role keeps enabled, trims every mounted file system weekly, the vfat ESP included. The role disables `btrfs-trim.timer`.
- **Balance:** a balance is rarely needed on a single device. The role disables `btrfs-balance.timer`; [MONITORING](MONITORING.md) describes when to run one by hand.

btrfsmaintenance's `btrfsmaintenance-refresh.path`, which would rewrite the timers' schedules from the periods in that file, stays disabled; the role enables and disables the timers itself.

### How to Inspect the Scrub

```bash
systemctl list-timers btrfs-scrub.timer fstrim.timer
sudo btrfs scrub status /
journalctl -u btrfs-scrub.service --since '40 days ago'
```

## 2. Snapshots with btrbk

`btrbk.timer` runs `btrbk run`, which takes the snapshots and prunes old ones. The package's timer runs daily; the role's drop-in, `/etc/systemd/system/btrbk.timer.d/override.conf`, makes it hourly, which the hourly part of the retention needs. These snapshots are separate from the system snapshots that Snapper takes of `/`, described in section 3.

The role writes `/etc/btrbk/btrbk.conf` from `btrbk_volumes`. By default:

- Snapshots of `/home`, `/srv/s`, and `/srv/u` go in `/.btrbk_snapshots`, on the same file system.
- The snapshot directory is itself a subvolume, which the role creates, so Snapper's snapshots of `/` leave btrbk's snapshots out.
- The snapshot directory is mode `0700`, owned by root. A snapshot keeps each file's mode from when it was taken, so a file made private since would stay readable to other users in older snapshots. The role also gives the directory the SELinux type the policy names for it, since a new subvolume's top directory has no label; the snapshots keep the labels of the files they hold.
- Each snapshot is read-only and named for its subvolume and time, such as `home.20261208T140000-0600`.
- The retention policy for `/home`, `24h 7d 4w`, keeps hourly snapshots for 24 hours, then one a day for 7 days, then one a week for 4 weeks, and `snapshot_preserve_min latest` always keeps the newest.
- `/srv/s` and `/srv/u` keep 4 hourly snapshots and 1 daily one, `4h 1d`. Source code is also on GitHub, and Syncthing copies the org files to other hosts, so these cover only recent work.
- Nested subvolumes are not part of a snapshot. The install creates subvolumes for caches, downloads, container images, the Trash, and `~/.ssh` inside the home directory, as [`docs/fedora-install-snapper-support.md`](../../../docs/fedora-install-snapper-support.md) describes, so they stay out of every snapshot.
- `locate` skips the snapshots: the `cli` role's `plocate_prunenames` includes `.btrbk_snapshots`.

These are snapshots on the same disk, not backups: they do not survive the disk failing.

To snapshot another file system, such as a data volume mounted at `/srv`, add a volume with its own snapshot directory and policy in the host's playbook, as `odroidh3plus.yml` does:

```yaml
btrbk_volumes:
  - volume: /
    snapshot_dir: /.btrbk_snapshots
    snapshot_preserve: 24h 7d 4w
    subvolumes:
      - home
  - volume: /srv
    snapshot_dir: /srv/.btrbk_snapshots
    snapshot_preserve: 24h 7d 4w 6m
    subvolumes:
      - .  # the subvolume mounted at /srv itself
```

An entry in `subvolumes` can have a retention policy of its own:

```yaml
subvolumes:
  - home
  - name: srv/s
    snapshot_preserve: 4h 1d
```

### How to Inspect btrbk

```bash
systemctl list-timers btrbk.timer
sudo btrbk dryrun
sudo btrbk list snapshots
journalctl -u btrbk.service --since '2 days ago'
```

`btrbk dryrun` shows what the next run would create and delete, which is the quickest check that the configuration does what it should.

### Restoring a File

Snapshots are read-only, so restore a file by copying it out of one, as root. `cp -a` keeps the file's owner, mode, and SELinux label:

```bash
sudo ls /.btrbk_snapshots/
sudo cp -a /.btrbk_snapshots/home.20261208T140000-0600/sean/notes.org ~/notes.org
```

## 3. System Snapshots with Snapper

The role installs `snapper`, creates its `root` configuration for `/` if it does not exist, and keeps the settings in `snapper_root_config` applied with `snapper -c root set-config`:

| Setting                  | Default | Why                                                                |
|--------------------------|---------|--------------------------------------------------------------------|
| `ALLOW_USERS`            | `user`  | Lets the playbook's user list and compare snapshots without `sudo` |
| `SYNC_ACL`               | `yes`   | Grants `ALLOW_USERS` read access to `/.snapshots`                  |
| `TIMELINE_CREATE`        | `no`    | No hourly snapshots; only the pre/post pairs below                 |
| `NUMBER_LIMIT`           | `35`    | Keeps the latest 35 `number` snapshots                             |
| `NUMBER_LIMIT_IMPORTANT` | `5`     | Keeps the latest 5 snapshots marked important                      |

Snapshots are taken around services rather than around every dnf transaction:

*   `ansible-pull.service` takes a pre snapshot before each run and a post snapshot after it (the `ansible_pull` role).
*   `dnf5-automatic.service` does the same around each automatic update (the `dnf_automatic` role). Plasma Discover's offline updates take no snapshot of their own; see Rolling Back.

A manual `dnf install` takes no snapshot. Before a risky manual change, take one by hand:

```bash
sudo snapper -c root create --description 'Before CHANGE' --cleanup-algorithm number
```

`snapper-cleanup.timer` prunes the `number` snapshots down to `NUMBER_LIMIT`. The role does not manage `snapper-timeline.timer`: with `TIMELINE_CREATE=no` it creates nothing, whether it is enabled or not.

There is no Snapper configuration for `/home`; btrbk snapshots it (section 2).

On graphical systems, the role also installs Btrfs Assistant, a GUI for browsing, comparing, and restoring Snapper snapshots.

### How to Inspect Snapper

```bash
snapper -c root list
snapper -c root get-config
systemctl status snapper-cleanup.timer
```

## 4. Bootable Snapshots with grub-btrfs

Fedora does not package grub-btrfs, so the role builds it from a pinned release of [its repository](https://github.com/Antynea/grub-btrfs). The `pinned_install` role downloads the release's tarball, checks it against the pinned checksum, and unpacks it into `/usr/local/lib/grub-btrfs/<version>`, with `current` pointing at it. It downloads only when that version is not installed yet, so a run that changes nothing needs no network.

The role then runs `make install` from `/usr/local/lib/grub-btrfs/current` when `pinned_install` reports, in `pinned_install_changed_tools`, that it moved grub-btrfs's `current` link: a first install, a new version, or a rollback to an older one. It also runs it when `/usr/bin/grub-btrfsd` is missing, as after a first install whose `make install` failed. Any other failed `make install` is not retried, since the next run finds `current` unchanged; run `sudo make -C /usr/local/lib/grub-btrfs/current install TEMP_DIR="$(mktemp -d)/temp"` by hand after fixing the cause; `TEMP_DIR` keeps `make` from writing into the release. `make install` overwrites `/etc/default/grub-btrfs/config`, so the role sets Fedora's GRUB 2 paths in it again afterward, from `grub_btrfs_config` in `vars/main.yml`. A change to either regenerates `/boot/grub2/grub.cfg` and restarts `grub-btrfsd.service`.

`grub-btrfsd.service` watches `/.snapshots` and regenerates the snapshot submenu whenever Snapper creates or deletes a snapshot. Snapshots boot read-only, with a writable overlay from `rd.live.overlay.overlayfs=1`, so a broken system can be booted from its last good snapshot.

To update grub-btrfs, check the [releases](https://github.com/Antynea/grub-btrfs/releases) for changes to the configuration file or the install. Then take the new tarball's checksum, and change `grub_btrfs_version` and the checksum in `grub_btrfs_pinned_tools`, in `vars/main.yml`, together:

```bash
curl -fsSL https://github.com/Antynea/grub-btrfs/archive/refs/tags/vVERSION.tar.gz | sha256sum
```

`pinned_install` keeps the two previous versions, so going back is the same change in reverse.

### Rolling Back

Neither rollback below has been rehearsed on these hosts yet; `post-bootc-spike-plan.md` tracks the rehearsal.

*   **Whole system:** reboot, choose **Fedora Linux snapshots** in the GRUB menu, and boot the snapshot to return to. In Btrfs Assistant, open **Snapper**, then **Browse/Restore**, select the snapshot, choose **Restore**, and reboot. `sudo btrfs-assistant-bin -l` and `sudo btrfs-assistant-bin -r INDEX` do the same from a shell.

    Before rebooting into a restored snapshot, remove any staged offline update from it. A snapshot taken while Discover had an update staged, as every ansible-pull snapshot is between staging and the next reboot, contains PackageKit's `/system-update` link, and the first boot then installs the update again, downloading it again if needed. Tested in a VM on 2026-12-22:

    ```bash
    sudo mount -o subvolid=5 "$(findmnt -no SOURCE / | sed 's/\[.*//')" /mnt
    sudo rm -f /mnt/root/system-update /mnt/root/var/lib/PackageKit/prepared-update /mnt/root/var/lib/PackageKit/offline-update-action
    sudo umount /mnt
    ```
*   **One run's changes:** `sudo snapper -c root undochange PRE..POST` reverts the files that changed between a pre and post snapshot, then relabel with `sudo restorecon -RF /`. `undochange` restores files without their SELinux labels: in a VM test, undoing an update that included systemd left `/usr/lib/systemd/systemd` labeled `lib_t`, and the system froze at boot until it was booted permissive.

### How to Inspect grub-btrfs

```bash
systemctl status grub-btrfsd.service
journalctl -u grub-btrfsd.service --since '7 days ago'
sudo grep -c menuentry /boot/grub2/grub-btrfs.cfg
readlink /usr/local/lib/grub-btrfs/current
```

## 5. Subvolumes

The role creates each subvolume in `btrfs_subvolumes` at the top level of the root file system, mounts it at its `path` through `/etc/fstab`, and makes the playbook's `user` its owner. By default these are `srv-s` at `/srv/s`, for source code, and `srv-u` at `/srv/u`, for org files. A host that needs none sets `btrfs_subvolumes: []`, and leaves them out of `btrbk_volumes`.

They are at the top level because a rollback replaces the `root` subvolume, and would leave behind any subvolume nested inside it.

Mounting a subvolume hides what is already in the directory at its `path`, so move any files there out of the way first. Removing an entry from the list leaves the subvolume, its mount, and its files in place.

### How to Inspect the Subvolumes

```bash
sudo btrfs subvolume list / | grep srv-
findmnt /srv/s
findmnt /srv/u
```
