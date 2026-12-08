# btrfs

Snapshots the `home` subvolume every hour with btrbk and scrubs every btrfs file system every month with btrfsmaintenance. The image installs both, in `images/scripts/base.sh`, and the role configures them.

## Snapshots

`btrbk.timer` runs `btrbk run`, which takes the snapshots and prunes the old ones. The package's timer runs daily; the role's drop-in, `/etc/systemd/system/btrbk.timer.d/override.conf`, makes it hourly, which the hourly part of the retention needs.

The role writes `/etc/btrbk/btrbk.conf` from `btrbk_subvolumes`, which names each subvolume and its snapshot directory by absolute path, with no `volume` section. By default:

- Snapshots of `/var/home`, the `home` subvolume, go in `/var/.btrbk_snapshots`. `/` is the read-only image, so the snapshot directory is in the `var` subvolume, on the same file system as `home`.
- The snapshot directory is itself a subvolume, which the role creates, so a snapshot of `var` would leave the snapshots out. It is mode `0700`: a snapshot keeps each file's mode from when it was taken, so a file made private since would stay readable to other users in older snapshots. The role gives it the SELinux type the policy names for it, `var_t`, since a new subvolume's top directory is `unlabeled_t`; the snapshots keep the labels of the files they hold.
- Each snapshot is read-only and named for its subvolume and time, such as `home.20261208T140000-0600`.
- The retention policy, `24h 7d 4w`, keeps hourly snapshots for 24 hours, then one a day for 7 days, then one a week for 4 weeks, and `snapshot_preserve_min latest` always keeps the newest.
- Nested subvolumes are not part of a snapshot. Each kickstart creates `~/.cache` and `~/.local/share/containers` as subvolumes, so caches and container images stay out of every snapshot.
- `locate` skips the snapshots: the `cli` role's `updatedb` prunes directories named `.btrbk_snapshots`.

To snapshot another subvolume, such as a data file system mounted at `/srv/data`, add it to `btrbk_subvolumes` by its real path, under `/var/srv`, with a snapshot directory on its own file system:

```yaml
btrbk_subvolumes:
  - path: /var/home
    snapshot_dir: /var/.btrbk_snapshots
    snapshot_preserve: 24h 7d 4w
  - path: /var/srv/data
    snapshot_dir: /var/srv/data/.btrbk_snapshots
    snapshot_preserve: 7d 8w 12m
```

### Restoring a file

Snapshots are read-only, so restore by copying out of one, as root, which keeps the file's owner and SELinux label:

```sh
sudo ls /var/.btrbk_snapshots/
sudo cp -a /var/.btrbk_snapshots/home.20261208T140000-0600/sean/notes.org ~/notes.org
```

## Scrub

`btrfs-scrub.timer` runs btrfsmaintenance's scrub monthly. A scrub reads all data and metadata and checks them against their checksums, so it finds silent corruption. It repairs what has a second copy and reports the rest: on a single device, btrfs keeps metadata twice (`DUP`) and data once.

The scrub script reads its mount points from `/etc/sysconfig/btrfsmaintenance`. Its default, `/`, scrubs nothing on a bootc host, where `/` is the composefs image, not btrfs. Its `auto` setting takes each file system's first mount in `findmnt`'s order, but the system file system is also mounted read-only at `/sysroot`, and a scrub through a read-only mount fails. So the role sets `BTRFS_SCRUB_MOUNTPOINTS` to the first writable mount of each mounted btrfs file system, from the mounts in the gathered facts, whatever their order. On a bootc host, that is `/etc`, the deployment's `/etc`, which is a writable bind mount on the system file system. A scrub through any mount covers the whole file system, so the logs say `Running scrub on /etc` for a scrub of everything, `home` included.

The role schedules no balance and no btrfs trim, and sets `BTRFS_BALANCE_PERIOD` and `BTRFS_TRIM_PERIOD` to `none` to match. Fedora's `fstrim.timer`, enabled in the image, trims every mounted file system weekly. A balance is rarely needed on a single device; [MONITORING](MONITORING.md) describes when to run one by hand. btrfsmaintenance's `btrfsmaintenance-refresh.path`, which would rewrite the timers' schedules from that file, stays disabled; the role enables the scrub timer itself.

## Image requirements

`btrbk` and `btrfsmaintenance`, from `images/scripts/base.sh`.

## Standard Fedora

The role works on standard Fedora with `btrbk_subvolumes` set to its layout, where `/` and `/home` are the `root` and `home` subvolumes:

```yaml
btrbk_subvolumes:
  - path: /home
    snapshot_dir: /.btrbk_snapshots
    snapshot_preserve: 24h 7d 4w
```

The scrub mount points need no change: `/` is writable there.
