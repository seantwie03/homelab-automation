# pinned_install Role - Monitoring

## Current Versions

```sh
ls -l /usr/local/lib/*/current
```

Expected: each tool's `current` points to the version its calling role pins, such as `grub_btrfs_pinned_tools` in the `btrfs` role's `vars/main.yml`. For a tool installed with `latest_install`, it points to the latest release as of the last `ansible-pull` run. If it stays behind, look for `The installed versions stay in use` in the run's log.

## Old Versions

```sh
for d in /usr/local/lib/*/; do printf '%s: ' "$d"; ls -t "$d" | grep -v current | tr '\n' ' '; echo; done
```

Expected: at most three version directories per tool, the current one and the two that were current most recently, newest first.

## Links

```sh
find /usr/local/bin /usr/local/share -xtype l -lname '/usr/local/lib/*/current/*'
```

Expected: no output. The role removes the links it made that its lists no longer name, and the `remove` entry point removes a tool's links with it, so a dangling link points into a tool dropped from a list without being removed, or was made by hand.
