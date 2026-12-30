# btrfs Role - Monitoring

## Managed Filesystems And Snapshot Policy

Read `btrbk_volumes` in the host playbook and the role defaults. Confirm the
deployed configuration agrees:

```sh
btrbk -c /etc/btrbk/btrbk.conf config print
findmnt -t btrfs -o TARGET,SOURCE,FSTYPE,OPTIONS
```

The default configuration manages `/` and snapshots `/home`, `/srv/s`, and `/srv/u`. Server hosts may also manage filesystems such as `/srv`.

Each `path` in `btrfs_subvolumes` should be a mounted subvolume, not a plain directory. `findmnt` prints nothing for one that is not mounted:

```sh
findmnt /srv/s
findmnt /srv/u
```

## btrbk Snapshots

```sh
btrbk -c /etc/btrbk/btrbk.conf list snapshots
```

Compare the snapshots with the configured volumes, subvolumes, and
`snapshot_preserve` policies in this repository. Allow for hosts being powered
off and for retention buckets to overlap. Investigate missing configured
subvolumes, unexpectedly stale snapshot history, command errors, or snapshots
that are not being pruned over time.

## Snapper Configuration

```sh
snapper list-configs
snapper -c root get-config
```

Expected: one configuration, `root` for `/`, and no `home` configuration. Its settings match `snapper_root_config` in the role defaults: `ALLOW_USERS` is the playbook's user, `SYNC_ACL=yes`, `TIMELINE_CREATE=no`, `NUMBER_LIMIT=35`, and `NUMBER_LIMIT_IMPORTANT=5`.

The pre/post snapshot pairs themselves are checked in the `ansible_pull` and `dnf_automatic` roles' MONITORING files. Here, check that cleanup keeps their number near `NUMBER_LIMIT`; a count far above it means `snapper-cleanup.timer` is not running:

```sh
snapper -c root list --columns number,type,date,cleanup,description | tail -n 5
snapper -c root list --columns cleanup | grep -c number
```

## grub-btrfs

```sh
systemctl is-enabled grub-btrfsd.service
systemctl is-active grub-btrfsd.service
readlink /usr/local/lib/grub-btrfs/current
grep -E '^GRUB_BTRFS_(SNAPSHOT_KERNEL_PARAMETERS|GRUB_DIRNAME|MKCONFIG|SCRIPT_CHECK)=' /etc/default/grub-btrfs/config
sudo grep -c menuentry /boot/grub2/grub-btrfs.cfg
journalctl -u grub-btrfsd.service --since '7 days ago' --no-pager
```

Expected:

- `grub-btrfsd.service` is enabled and active.
- `current` points to `grub_btrfs_version` from the role's `vars/main.yml`.
- The four settings from `grub_btrfs_config` in the role's `vars/main.yml` are uncommented.
- `/boot/grub2/grub-btrfs.cfg` has at least one menu entry per Snapper snapshot, and was modified after the newest snapshot.
- The journal shows the snapshot menu being regenerated, with no errors from `grub2-mkconfig` or `grub2-script-check`.

## Filesystem Usage

```sh
sudo btrfs filesystem usage /
```

Repeat for every distinct managed filesystem, such as `/srv`.

| Metric               | Follow up when   |
|----------------------|------------------|
| `Free (estimated)`   | Less than 30 GiB |
| `Data` used          | Greater than 90% |
| `Metadata` used      | Greater than 75% |
| `Device unallocated` | Less than 10 GiB |
| `Device missing`     | Nonzero          |

High allocated-chunk utilization is different from low filesystem free space.
Review both before recommending a balance.

Treat high `Data` or `Metadata` usage as an attention item only when it is paired
with low `Device unallocated`, low `Free (estimated)`, failed allocation or ENOSPC
messages in the journal, or failed maintenance jobs. High metadata usage within
the currently allocated metadata block groups does not mean the filesystem is
close to its total metadata limit when the device still has plenty of
unallocated space; Btrfs can allocate additional metadata block groups as needed.

The role schedules no balance. When `Device unallocated` runs low because many data block groups are mostly empty, a balance that relocates only nearly empty block groups returns their space to unallocated:

```sh
sudo btrfs balance start -dusage=10 -musage=5 /
```

Trimming does not change these allocation percentages; it only tells the SSD which freed blocks it can discard.

## Device Errors And Scrub

```sh
sudo btrfs device stats /
sudo btrfs scrub status /
grep -E '^BTRFS_(SCRUB_MOUNTPOINTS|BALANCE_PERIOD|TRIM_PERIOD)=' /etc/sysconfig/btrfsmaintenance
```

Repeat for every distinct managed filesystem.

Expected:

- All device error counters are zero.
- The latest scrub finished successfully with no errors, within the last month or so.
- `BTRFS_SCRUB_MOUNTPOINTS` is `auto`, and the two periods are `none`.

Persistent device errors require investigation even if the latest scrub
completed successfully.

## Timers And Last Results

```sh
systemctl list-timers \
    btrbk.timer \
    btrfs-scrub.timer \
    fstrim.timer \
    snapper-cleanup.timer \
    --all
systemctl is-enabled btrfs-balance.timer btrfs-trim.timer btrfsmaintenance-refresh.path
```

| Timer                   | Expected cadence |
|-------------------------|------------------|
| `btrbk.timer`           | Hourly           |
| `btrfs-scrub.timer`     | Monthly          |
| `fstrim.timer`          | Weekly           |
| `snapper-cleanup.timer` | Hourly           |

`btrfs-balance.timer`, `btrfs-trim.timer`, and `btrfsmaintenance-refresh.path` should be disabled: `fstrim.timer` does the trimming, and the role schedules no balance. Oneshot maintenance services are normally inactive between runs. Judge them by their last result and journal:

```sh
systemctl show btrbk.service btrfs-scrub.service \
    fstrim.service snapper-cleanup.service \
    -p Id -p Result -p ExecMainStatus
journalctl -u btrbk.service -u btrfs-scrub.service \
    -u fstrim.service -u snapper-cleanup.service \
    --since '40 days ago' --no-pager
```
