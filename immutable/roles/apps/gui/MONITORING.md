# gui Role - Monitoring

## Kitty

```sh
readlink /usr/local/lib/kitty/current
kitty --version
man -w kitty kitty.conf
find /usr/local/bin /usr/local/share -xtype l -lname '/usr/local/lib/kitty/current/*'
```

Expected: `current` names the version in `vars/main.yml`, `kitty --version` reports it, both man pages resolve, and `find` prints nothing, since it lists dangling links into Kitty. `~/.config/kitty` should link to `dotfiles/kitty`, and `dotfiles/kitty/machine-specific.conf` to the host's `<hostname>.conf`:

```sh
readlink ~/.config/kitty /var/lib/homelab-automation/dotfiles/kitty/machine-specific.conf
```

## Flatpaks

```sh
flatpak list --system --app --columns=application,version
flatpak remote-ls --system --updates
```

Expected: the list includes every app in `gui_flatpaks`, and the updates list is empty or short. Updates waiting for weeks mean nobody is applying them; apply them with `flatpak update` or Discover.

## Zoom and Chrome

Both come from the image:

```sh
rpm -q zoom google-chrome-stable
```

## Printing and discovery

```sh
systemctl is-enabled cups.socket cups.path avahi-daemon.service
systemctl is-active avahi-daemon.service
lpstat -r
```

Expected: all three units `enabled`, Avahi `active`, and `lpstat -r` starts CUPS through its socket and reports `scheduler is running`. An empty printer list is acceptable when no printer has been configured. Inspect the journals for discovery, driver, or queue failures:

```sh
journalctl -u cups.service -u avahi-daemon.service -b -p warning --no-pager
```
