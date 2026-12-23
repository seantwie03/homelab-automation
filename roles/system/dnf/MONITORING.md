# dnf Role - Monitoring

## Package Health

```sh
sudo rpm --verifydb
sudo rpm -qa >/dev/null
sudo dnf check
```

All three commands should complete without output. Signature errors, unreadable
RPM headers, or dependency problems require investigation before unattended
updates can be trusted.

## Timers

```sh
systemctl list-timers \
    dnf-makecache.timer \
    --all
systemctl --user list-timers dnf-makecache.timer --all
```

| Timer                        | Expected schedule                                       |
|------------------------------|---------------------------------------------------------|
| System `dnf-makecache.timer` | Every 4 hours, persistent, up to 5 minutes random delay |
| User `dnf-makecache.timer`   | Every 4 hours, persistent, up to 5 minutes random delay |

The user timer exists so package metadata remains available to unprivileged DNF
commands. Both services force a refresh on every run, so repository-specific
expiration times cannot leave metadata stale between timer activations.

## Metadata Refresh

```sh
systemctl show dnf-makecache.service -p Result -p ExecMainStatus
journalctl -u dnf-makecache.service --since '12 hours ago' --no-pager

systemctl --user show dnf-makecache.service -p Result -p ExecMainStatus
journalctl --user -u dnf-makecache.service \
    --since '12 hours ago' --no-pager
```

Expected:

- The last result is successful.
- Both services check every enabled repository and report `Metadata cache
  created.`
- The user service completes its DNS pre-check (`wait-dns-online.sh`) before refreshing metadata. The journal ends the check with `DNS is online (attempt N/30)`; a few `DNS not ready` attempts before it are normal right after boot or wake.
- `systemctl cat` shows `dnf5 makecache --refresh` for both services.

Oneshot services are normally inactive between runs.
