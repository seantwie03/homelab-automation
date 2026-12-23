# DNF Automatic

Applies package updates on a weekly schedule with `dnf5-automatic`, while the system runs. A host that should install updates at reboot instead leaves this role out and uses Plasma Discover; see `docs/guides/kde/kde.org`.

This role manages:

- `dnf5-automatic.timer`, on Tuesdays at 23:00 with no randomized delay.
- `/etc/dnf/automatic.conf`, rendered from role defaults.
- A notification helper at `/usr/local/bin/dnf-automatic-notify.sh`. It sends a desktop notification with the number of upgraded packages, and a persistent one when a reboot is needed. On headless systems with no user session, it exits without sending anything.

The update service is ordered after DNS readiness, Ansible Pull, and the system metadata refresh from the `dnf` role, which this role depends on. Its service override also wraps each run in Snapper pre/post snapshots.

## Variables

`dnf_automatic_reboot` controls whether automatic updates reboot the system. Valid values are `never`, `when-needed`, and `always`; the default is `never`.

See `MONITORING.md` for the timer schedule, update logs, and snapshot verification.
