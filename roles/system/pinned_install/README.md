# Pinned Install

Installs release builds into `/usr/local` for every user, with one of two entry points: `versioned_install` installs the versions its caller names, and `latest_install` the latest GitHub releases. It downloads each tool's release, verifies its checksum, unpacks it into a directory of its own per version, and links its commands and bash completions into place. Other roles include it at the point they need their tools, each with its own list:

```yaml
- name: grub-btrfs release is unpacked into /usr/local/lib
  ansible.builtin.include_role:
    name: pinned_install
    tasks_from: versioned_install
  vars:
    versioned_install_tools: "{{ grub_btrfs_pinned_tools }}"
```

## Installing the latest release

For a tool that releases too often to update by hand, such as a coding agent, `latest_install` takes the repository and the asset's name instead of a version, URL, and checksum:

```yaml
- name: opencode is installed
  ansible.builtin.include_role:
    name: pinned_install
    tasks_from: latest_install
  vars:
    latest_install_tools:
      - name: opencode
        repo: anomalyco/opencode
        asset: opencode-linux-x64.tar.gz
        format: tar
        links:
          - {command: opencode, path: opencode}
```

On every run it looks up each tool's latest release and hands it to `versioned_install`, so everything below applies to both. The version is the release's tag without the text before its first digit, and the checksum is the digest GitHub publishes for the asset. That digest shows the download is the file on GitHub, but nobody has reviewed the release, as someone does when changing a pinned version.

If GitHub does not answer, the release lacks the asset, or the install fails, the installed version stays in use and the run continues, with one rescued task in the recap if the install failed. The run fails only when a tool in the list is not installed yet.

Steps specific to one tool stay in the calling role, after the include, such as the `btrfs` role's `make install` of grub-btrfs from its unpacked release.

## Layout

```text
/usr/local/lib/<name>/<version>/                         the unpacked release, with its completions
/usr/local/lib/<name>/current                            -> <version>
/usr/local/bin/<command>                                 -> /usr/local/lib/<name>/current/<path>
/usr/local/share/bash-completion/completions/<command>   -> /usr/local/lib/<name>/current/<file>
/usr/local/share/<dest>                                  -> /usr/local/lib/<name>/current/<src>
```

A completion's file exists once, in the version directory, and bash-completion loads it through its link the first time the command is completed. A completion that must load when the shell starts instead, because it also completes other commands, as fzf's `**` trigger does, needs a step of its own in the calling role, since `pinned_install` links completions only where bash-completion loads them on demand.

Every command, completion, and integration link goes through `current`, so switching versions changes only that link, which Ansible replaces atomically. Root owns everything, so no user, an agent included, can change the tools. The `current` symlink points to the version by a relative path.

## Tool fields

`meta/argument_specs.yml` is the contract for each entry in `versioned_install_tools`: every field, its type and allowed values, and its rules. Read it with:

```sh
ansible-doc -t role -r roles/system pinned_install
```

In short, each entry is one tool:

- `name`: its directory under `/usr/local/lib`.
- `version`: names its version directory.
- `url` and `checksum`: the release asset and its checksum, such as `sha256:<hex>`.
- `format`: `tar` for a tar archive, `zip`, or `binary` for a single executable.
- `strip`: for a `tar`, how many leading directories to remove when unpacking.
- `links`: each command to link into `/usr/local/bin`, as `command` and its `path` in the version directory. For a `binary`, the path names the downloaded file. A tool with no commands, such as a font or a source tree, leaves it out.
- `completions`: each command's bash completion, of one of two kinds, which loads on the command's first completion from `/usr/local/share/bash-completion/completions`:
  - `path`: a file the release ships, in the version directory.
  - `args`: arguments that make the tool print its completion, generated once per version, during the staged install, into `<command>.bash` in the version directory.
- `integration_links`: files that integrate the tool with the system, such as desktop entries, icons, and man pages, each as `src`, its path in the version directory, and `dest`, the link's path under `/usr/local/share`. Desktop sessions find desktop entries in `/usr/local/share/applications` and icons in `/usr/local/share/icons`; KDE apps search an icon directory created during a session only after reloading the icon theme, so when the role creates integration links, a handler sends each logged-in user's session the signal that reloads it, and `man` finds pages in `/usr/local/share/man` for commands in `/usr/local/bin`. Neovim's, for example:

  ```yaml
  integration_links:
    - {src: share/applications/nvim.desktop, dest: applications/nvim.desktop}
    - {src: share/icons/hicolor/128x128/apps/nvim.png, dest: icons/hicolor/128x128/apps/nvim.png}
    - {src: share/man/man1/nvim.1, dest: man/man1/nvim.1}
  ```

  A `src` that ends in a glob, `*` or `?` in its last segment, stands for every file it matches, each linked by its own name into the directory `dest` names, which ends in `/`. gh's 243 man pages take one entry:

  ```yaml
  integration_links:
    - {src: share/man/man1/*.1, dest: man/man1/}
  ```

  The role reads the version directory on every run, so a new version's files are linked, and pruning removes the links of files a glob no longer matches. A glob that matches nothing fails the run, since the release has changed its layout, and so does a match whose name holds a line break. Both checks run before `current` switches to the new version, so after a failed version bump, the previous version stays in use with its links. Any other character is fine: links travel through the role as `[src, dest]` pairs, never as text split at a separator. A run creates only the links that are missing, all with one `xargs ln` command rather than a module call per link, so a glob over hundreds of files adds well under a second to a first install, and one `find` to later runs.

  A `src` of `.` links the version directory itself, through `current`, such as a font's, which fontconfig finds in `/usr/local/share/fonts`:

  ```yaml
  integration_links:
    - {src: ., dest: fonts/iosevka-curly}
  ```

  The link stays the same across versions, and resolves to the new version's directory once `current` switches. Fontconfig rescans a font directory when its modification time changes, and each version's directory has its own, so a new version's fonts are found without anything else noticing the switch. Linking each font file instead would keep the same link names across versions, and fontconfig would keep its cache of the old files.

## Input Validation

Ansible enforces what the argument spec can express: required fields, types, `format`'s choices, and that a completion has exactly one kind. The spec cannot express patterns or conditions between fields, so the role checks those for every tool before installing any, and a bad entry fails the run before anything changes. The spec states each of these rules in its field's description, marked "Checked by the role":

- `pinned_install_keep_old` is 0 or more.
- Tool names, link commands, completion commands, integration link destinations, and URLs are each unique across the list. Each tool has one `current` link, each command one link, each completion one file, and each integration link one destination, so two entries naming the same one would replace each other on every run. A repeated URL is usually an entry copied from another tool and not fully updated. The failure names the repeated values.
- `name` and `version` are plain directory names, and `version` is not `current`. Pruning removes directories beside a version, so neither may reach outside its tool's directory.
- `strip` is 0 or more, and only for a `tar`.
- A `binary` has at least one command, and links one file at the top of its version directory, though more than one command may link it. Other tools may have none.
- Command names are plain names, so links stay in their directories.
- Paths are relative, made of letters, digits, and `._+-` separated by single slashes, with no `.` or `..` segment, so they stay inside the version directory.
- A generated completion is for one of the tool's own commands.
- No integration link goes under `bash-completion/`, which `completions` owns. Its `dest` follows the path rules above, so it stays under `/usr/local/share`. Its `src` is either `.`, the version directory, or a path that may end in a glob, `*` or `?` in its last segment only, exactly when `dest` ends in `/`. Integration link destinations are unique within the list as written, and again after globs expand, before pruning.

Uniqueness holds within one list. Two roles that each include `pinned_install` with their own list are checked separately, so a command both lists link would still collide; command names must be unique across callers.

## Installing

A version directory is moved into place only when its install is complete, so its existence marks the version as installed:

1. The role creates a staging directory under `/var/tmp`, called `<staging>` in the steps below. It has a random name, such as `/var/tmp/pinned_install-gh-2.106.0-k3x9q1`, and only root can read it. `/var/tmp` is writable by every user, so a fixed name would let another user create it in advance, or change what is staged before root moves it into `/usr/local`.
2. For a `tar` or `zip`, it downloads the release to `<staging>/release`, verifies its checksum, and unpacks it into `<staging>/<version>`, owned by root and readable by every user, whatever modes the archive stores: a release zipped with private modes, such as Ubuntu's font zip with its `0600` files, would otherwise install files only root can read. Nothing it unpacks is writable by group or others, and only directories and files the archive marks executable are executable. For a `binary`, it downloads the file straight into `<staging>/<version>`, as `0755` under its command's path; `get_url` writes the file there only once its checksum matches, so a failed check leaves no partial download.
3. It generates the tool's completions in `<staging>/<version>`: runs the staged command for each one, without a shell, and writes its output with `copy`, which sets mode `0644` whatever the umask of whoever runs the playbook, and writes each file whole. A command that fails stops the install before anything is written.
4. It moves `<staging>/<version>` to `/usr/local/lib/<name>/<version>` with `mv`, first creating `/usr/local/lib/<name>` for a tool's first install. Where `/var/tmp` and `/usr/local` share a file system, this is an atomic rename; in this repository's btrfs layout it is a copy, as "Limits" describes.
5. It restores the version's SELinux labels with `restorecon`, where SELinux is enabled. Files created under `/var/tmp` carry its label, `tmp_t`, and moving the files won't change it. The role gathers the SELinux fact itself if its caller has not, so a caller with `gather_facts: false` still gets correct labels.
6. It removes the staging directory, whether the install succeeded or not.

A failed download, checksum, unpack, or completion stops the run with "failed to install, and nothing was installed", and leaves nothing behind: no version directory, and for a first install, no tool directory either. An interrupted run, such as a power loss mid-install, can leave a `pinned_install-*` staging directory, which `systemd-tmpfiles` removes from `/var/tmp` after 30 days.

After the install, the role prepares, in the installed version, any completion listed after that version was installed, since staging runs only for a new version.

## Links

After installing every tool in its list, the role removes the links it made that no entry names any more, such as the link of a command dropped from `links`, of a dropped completion, or of a dropped integration link. It recognizes its own links by their targets: a link in `/usr/local/bin` or anywhere under `/usr/local/share` that points through the `current` link of a tool its list installs. It removes them with one `rm` command, however many there are. A removed integration link can leave its directory empty, such as `/usr/local/share/icons/hicolor/128x128/apps`; the role leaves directories in place. Links into any other directory, such as another caller's tools, are left alone.

## Removing

The role's `remove` entry point removes tools it installed, by name: each one's directory, `/usr/local/lib/<name>`, and its links. To remove a tool, take it out of its caller's list, and include the entry point in `pre_tasks` of each playbook that uses the caller:

```yaml
- name: agg is removed
  ansible.builtin.include_role:
    name: pinned_install
    tasks_from: remove
  vars:
    pinned_install_removed_tools: [agg]
```

Once every host has run it, the include can come out.

The entry point removes only what `pinned_install` installed:

- Each name must be a plain directory name, as a tool's `name` must, so `/usr/local/lib/<name>` cannot point outside `/usr/local/lib`. A bad name fails the run before anything is removed.
- It removes a directory only if the directory has its own `current` link, which every tool `pinned_install` installs has. A directory without one was put there by something else, such as Python packages in `/usr/local/lib/python3.x` on standard Fedora; the entry point reports it and leaves it in place.
- It removes the links in `/usr/local/bin` and under `/usr/local/share` that point through the tool's `current` link, also for a tool whose directory is already gone, as after an interrupted removal.

A run that removes nothing changes nothing, so the include can stay until every host has run it.

## Old versions

A tool keeps its current version and the `pinned_install_keep_old` (default 2) versions that were current most recently, so switching back to one of them needs no download. The role removes older ones.

### How the role decides

Each version directory's modification time records when that version last became current. For each tool, in order, the role:

1. Installs the version, completions included, if its directory does not exist, as "Installing" describes.
2. Points `current` at the version. The task reports a change only when the link moves.
3. If the link moved, touches the version's directory, setting its modification time to now.
4. Lists the tool's version directories, leaving out `current`, which is a link; leaves out the current version; sorts the rest by modification time, newest first; keeps the first `pinned_install_keep_old`; and removes the rest.

The version being switched away from is not touched: its timestamp stays the time it last became current. Only one version is current at a time, so each stops being current when the next one starts, and ordering versions by when each last became current is the same as ordering them by when each was last in use. Version numbers play no part, so a rollback keeps the version rolled back to, the one known to work, over a newer one that was abandoned.

### Why the touch matters

For a new version, the touch changes nothing: creating and unpacking its directory set its timestamp moments earlier. It matters when `current` switches to a version already on disk, such as a rollback. Nothing is written into that directory then, so without the touch it would keep the timestamp of its first install, rank as old, and be the first removed at the next install.

This sequence, run with `bat` in the x1carbon18 VM on 2026-11-29 with the role as it is and with a copy that skips the touch, shows the difference. Both keep the same versions until the install after the rollback:

| Step               | Current | Kept with the touch | Kept without it |
|--------------------|---------|---------------------|-----------------|
| Install A (0.23.0) | 0.23.0  | none                | none            |
| Install B (0.24.0) | 0.24.0  | A                   | A               |
| Install C (0.25.0) | 0.25.0  | B, A                | B, A            |
| Install D (0.26.0) | 0.26.0  | C, B                | C, B            |
| Roll back to B     | 0.24.0  | D, C                | D, C            |
| Install E (0.27.0) | 0.27.0  | **B, D**            | **D, C**        |

Without the touch, installing E removes B, the version rolled back to, and keeps C.

### Limits

- A directory's modification time also changes when an entry directly inside it is added, removed, or renamed; changes deeper down, such as inside `bin/`, do not affect it. The role writes into a version directory only while installing it or preparing its completions, and only root can write there. A change by hand directly inside an old version's directory makes that version count as recently current, so it survives the next pruning.
- The order relies on the clock moving forward. A clock set backwards between two switches could misorder them.
- Pruning runs with each tool. A lower `pinned_install_keep_old` removes versions at that tool's next run.
- The move in "Installing" is an atomic rename only when `/var/tmp` and `/usr/local` share a file system. In this repository's btrfs layout, from `docs/fedora-install-snapper-support.md`, `/var/tmp` is its own subvolume, so `mv` copies the version directory instead. The copy takes well under a second and happens only when a version is first installed, but a power loss during it can leave a partial version directory, which counts as installed. A partial directory shows itself when the tool fails to run or its caller's next step fails. To recover, delete `/usr/local/lib/<name>/<version>` and run the playbook again. Rolling back to an earlier version in the playbook switches `current` back, but leaves the partial directory, which would count as installed if that version were pinned again.

## Role Variables

For the `versioned_install` entry point:

- `versioned_install_tools`: the tools to install. Required.
- `pinned_install_keep_old`: how many versions besides the current one stay installed. Default `2`.

For the `latest_install` entry point:

- `latest_install_tools`: the tools to install. Required.
- `pinned_install_keep_old`: how many versions besides the current one stay installed. Default `2`.

For the `remove` entry point:

- `pinned_install_removed_tools`: the tools to remove, by name. Required.

## Results

`versioned_install`, also when `latest_install` calls it, sets one fact for its caller:

- `pinned_install_changed_tools`: the names of the tools in `versioned_install_tools` whose `current` link moved during this include, in the list's order. That is a tool's first install, a new version, or a switch back to a version already installed. A run that changes no tool's `current` leaves it empty.

`register` on an `include_role` task records the include, not the tasks inside it, so it reports no change even when the role installed a version. A caller with steps of its own that must run only when a tool's version changes, such as building it, reads this fact right after the include instead:

```yaml
- name: grub-btrfs is installed from the release
  ansible.builtin.command:
    cmd: make install
    chdir: /usr/local/lib/grub-btrfs/current
  when: "'grub-btrfs' in pinned_install_changed_tools"
```

Each include starts the list empty, so it holds only that include's tools. A caller that includes the role twice reads each result before the next include.

The list records that `current` moved, not that the caller's own step after it succeeded. If that step fails, the next run finds `current` unchanged and does not list the tool again, so a caller whose step installs files outside `/usr/local/lib/<name>` also checks for them, as the `btrfs` role does for grub-btrfs.

## Requirements

The role writes only under `/usr/local`. It installs what it needs to unpack and complete: `tar`, `unzip` for `zip` releases, and `bash-completion`.
