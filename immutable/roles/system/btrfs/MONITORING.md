# btrfs Role - Monitoring

On a bootc host, `/` is the composefs image, not btrfs, so run the `btrfs` commands below on `/var`, or on another btrfs mount point. Any mount of a file system reports on the whole file system.

## Snapshots

```sh
sudo btrbk config print
sudo btrbk list snapshots
```

Expected: the configuration names the subvolumes in `btrbk_subvolumes`, `/var/home` by default, with their snapshot directories and `snapshot_preserve` policies, and each subvolume has a snapshot from the last hour, if the host was on, and older ones thinning out under its policy. Allow for hosts being powered off and for retention buckets overlapping. Investigate a configured subvolume with no snapshots, a newest snapshot more than a few hours old on a host that was on, command errors, or snapshots that are not pruned over time.

## Filesystem usage

```sh
sudo btrfs filesystem usage /var
```

Repeat for every other btrfs file system, such as a data volume under `/srv`.

| Metric               | Follow up when   |
|----------------------|------------------|
| `Free (estimated)`   | Less than 30 GiB |
| `Data` used          | Greater than 90% |
| `Metadata` used      | Greater than 75% |
| `Device unallocated` | Less than 10 GiB |
| `Device missing`     | Nonzero          |

High allocated-chunk utilization is different from low file system free space. Treat high `Data` or `Metadata` usage as an attention item only when it is paired with low `Device unallocated`, low `Free (estimated)`, failed allocation or ENOSPC messages in the journal, or failed maintenance jobs. High metadata usage within the currently allocated metadata block groups does not mean the file system is close to its metadata limit while the device has plenty of unallocated space; btrfs allocates more metadata block groups as needed.

The role schedules no balance. When `Device unallocated` runs low because many data block groups are mostly empty, a balance that relocates only nearly empty block groups returns their space to unallocated:

```sh
sudo btrfs balance start -dusage=10 -musage=5 /var
```

## Device errors and scrub

```sh
sudo btrfs device stats /var
sudo btrfs scrub status /var
grep -E '^BTRFS_(SCRUB_MOUNTPOINTS|BALANCE_PERIOD|TRIM_PERIOD)=' /etc/sysconfig/btrfsmaintenance
```

Expected:

- All device error counters are zero.
- The latest scrub finished with no errors, within the last month or so.
- `BTRFS_SCRUB_MOUNTPOINTS` names one writable mount point per btrfs file system, `/etc` for the system file system, and the two periods are `none`.

Persistent device errors need investigation even when the latest scrub found nothing.

## Timers and last results

```sh
systemctl list-timers btrbk.timer btrfs-scrub.timer fstrim.timer --all
systemctl is-enabled btrfs-balance.timer btrfs-trim.timer btrfsmaintenance-refresh.path
```

| Timer               | Expected cadence |
|---------------------|------------------|
| `btrbk.timer`       | Hourly           |
| `btrfs-scrub.timer` | Monthly          |
| `fstrim.timer`      | Weekly           |

`btrfs-balance.timer`, `btrfs-trim.timer`, and `btrfsmaintenance-refresh.path` should be disabled: Fedora's `fstrim.timer` does the trimming, and the role schedules no balance. The services are oneshot or finish between runs, so judge them by their last result and journal:

```sh
systemctl show btrbk.service btrfs-scrub.service fstrim.service \
    -p Id -p Result -p ExecMainStatus
journalctl -u btrbk.service -u btrfs-scrub.service \
    --since '40 days ago' --no-pager
```
