# DNF

Keeps package metadata fresh on every host.

This role manages:

- System `dnf-makecache.timer` overrides that force all enabled repositories to be checked every four hours.
- A user `dnf-makecache.timer` that performs the same forced refresh for the separate unprivileged DNF cache, with lingering enabled for `user` so the user manager and timer run even when the user is not logged in.

Both metadata services use `dnf5 makecache --refresh`. Without `--refresh`, DNF5 skips repositories whose metadata has not expired yet. A repository can then expire between timer runs and make the next interactive DNF command wait for a refresh.

The role installs no updates. The `dnf_automatic` role applies them on a weekly timer. On a host without that role, Plasma Discover can stage them and install them at the next reboot, with the settings `docs/guides/kde/kde.org` lists.

See `MONITORING.md` for package health checks, timer schedules, and metadata refresh checks.
