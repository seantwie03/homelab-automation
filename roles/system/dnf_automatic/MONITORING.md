# dnf_automatic Role - Monitoring

Package health and metadata refresh checks are in the `dnf` role's `MONITORING.md`.

## Automatic Updates

```sh
systemctl status dnf5-automatic.timer --no-pager
systemctl show dnf5-automatic.service -p Result -p ExecMainStatus
journalctl -u dnf5-automatic.service --since '8 days ago' --no-pager
systemctl cat dnf5-automatic.timer dnf5-automatic.service
```

Expected:

- The timer is enabled and active, scheduled for Tuesday at 23:00 with no random delay.
- A continuously running host has a successful transaction on its weekly
  schedule.
- The journal reports `Transaction finished.` when updates were available.
- The effective service orders itself after DNS, Ansible Pull, and the system
  metadata refresh.

The timer is persistent. The role override changes only `OnCalendar` and the
randomized delay, so `Persistent=yes` from the packaged timer still applies. A
host that was off at the scheduled time still runs the missed transaction shortly after it
next starts, for example early Wednesday. A week with no run means the host
stayed off or the service failed, so investigate it instead of assuming a
skipped week.

## Snapper Pre/Post Snapshots

```sh
snapper -c root list | grep dnf5-automatic
```

Recent completed runs should have matching `Before dnf5-automatic` and `After
dnf5-automatic` snapshots using the `number` cleanup algorithm. The snapshots
wrap the service, so a run with no package changes may still create a pair.
