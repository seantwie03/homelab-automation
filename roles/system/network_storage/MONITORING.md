# network_storage Role - Monitoring

## Expected Mounts

Read `nfs_mounts` from the role defaults and host variables. Then compare it with the deployed configuration:

```sh
findmnt --fstab
systemctl list-units --type=automount --all
systemctl list-units --type=mount --all
```

NFS shares are mounted only on request, so they have no automount unit, and an
inactive mount unit is normal.

## Trigger And Verify

For each configured NFS path, as `user` and without `sudo`:

```sh
mount /srv/nfs/tier1
findmnt /srv/nfs/tier1
umount /srv/nfs/tier1
```

Use the actual configured paths. The options that `findmnt` prints should
include `softerr`, `timeo=50`, and `retrans=2`. Leave a share mounted if it was
mounted before the check.

## Access

Only root and members of `network_share_group` can enter the directory that holds
the mount points. Expect `drwxr-x---`, owner `root`, and that group, and only the
intended users in it:

```sh
stat -c '%A %U:%G %n' /srv/nfs
getent group networkshare
```

## Failures

```sh
systemctl --failed --type=mount --type=automount --no-pager
journalctl -b -u remote-fs.target -u local-fs.target --no-pager
```

For a failed generated unit, inspect its status and journal. Distinguish an
unreachable NFS server from DNS, permissions, stale file handles, and local
mount configuration errors.
