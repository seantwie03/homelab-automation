# gui Role - Monitoring

## Printing and Discovery

```sh
systemctl is-active cups.service avahi-daemon.service
lpstat -r
lpstat -p
```

CUPS and Avahi should be active. An empty printer list is acceptable when no
printer has been configured. Inspect service journals for discovery, driver, or
queue failures:

```sh
journalctl -u cups.service -u avahi-daemon.service \
    -b -p warning --no-pager
```

## Graphical User Services and Autostart

Zoom should be installed from the version-pinned official RPM:

```sh
rpm --nosignature --nodigest -q zoom
```

The role disables RPM signature verification only for this package because
RPM 6 rejects Zoom's current signing key. It also bypasses RPM's incorrect
Btrfs free-space result. The downloaded RPM is still verified against the
SHA-256 checksum pinned in `defaults/main.yml`. This is a known problem with
upstream Zoom's package. Nothing can be done by the user to fix this issue.

Wayscriber, the screen annotation tool, comes from `/usr/local`, and does not run in the background:

```sh
readlink -f /usr/local/bin/wayscriber ~/.config/wayscriber
wayscriber --version
rpm -q wayscriber
systemctl --user is-enabled wayscriber.service
```

Expected: the first path is under `/usr/local/lib/wayscriber`, the second is `/opt/homelab-automation/dotfiles/wayscriber`, the version is the one in `vars/main.yml`, and neither the package nor the service exists.

Solaar should not start at login:

```sh
cat ~/.config/autostart/solaar.desktop
systemctl --user list-unit-files 'app-solaar@*' --no-pager
```

Expected: the file contains `Hidden=true`, and no `app-solaar@autostart.service` unit is listed. The unit is generated from the package's `/etc/xdg/autostart/solaar.desktop` when the override is missing.

