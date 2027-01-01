# Fedora Install with Snapper Support

How to install Fedora KDE on a btrfs layout that Snapper can snapshot and roll back. Sections 1 and 2 follow [SysGuides' Fedora 44 guide](https://sysguides.com/fedora-44-with-btrfs-snapshot-and-rollback-support) (updated 2026-05-23), adapted for KDE. Sections 3 and 4 take the guide's post-install steps that run once, and the README's Getting Started steps. The [last section](#what-the-playbook-does) lists what the playbook sets up instead.

## Differences from the guide

- KDE Plasma uses Plasma Login Manager, so the layout has a `plasmalogin` subvolume at `/var/lib/plasmalogin` where the guide's GNOME layout has `gdm` at `/var/lib/gdm`.
- The guide's post-install script, `sysguides-snapper-fedora/install.sh`, is not used. It installs libdnf5 actions that take a Snapper snapshot around every dnf transaction. Here, Snapper snapshots are taken around `ansible-pull.service` and `dnf5-automatic.service` instead, by the `ansible_pull` and `dnf` roles. The rest of what the script does is in the playbook, as the last section describes.

## Prerequisites

- A UEFI machine. Secure Boot can stay on: Fedora's shim, GRUB, and kernels are signed, and grub-btrfs boots snapshots with the same signed kernels.
- The Fedora KDE Plasma Desktop live ISO, written to a USB drive.

## 1. Partitions and subvolumes

The examples use `/dev/nvme0n1`; check the disk's name in the installer. There is no separate `/boot` partition: the kernel and initramfs live on the btrfs root, so they roll back with the rest of the system. There is no swap partition, since Fedora swaps to zram.

| Partition        | Size             | Filesystem | Mount point | Label  |
|------------------|------------------|------------|-------------|--------|
| `/dev/nvme0n1p1` | 1 GiB            | vfat (ESP) | `/boot/efi` | ESP    |
| `/dev/nvme0n1p2` | rest of the disk | btrfs      | none        | FEDORA |

The btrfs partition holds these subvolumes. Snapper's `root` configuration snapshots only `root`; every other subvolume keeps its contents when the system rolls back.

| Subvolume     | Mount point            | Why it is separate                                  |
|---------------|------------------------|-----------------------------------------------------|
| `root`        | `/`                    | The system that is snapshotted and rolled back      |
| `home`        | `/home`                | User data stays put when the system rolls back      |
| `opt`         | `/opt`                 | Third-party software, and `/opt/homelab-automation` |
| `cache`       | `/var/cache`           | Keeps caches out of snapshots                       |
| `log`         | `/var/log`             | Logs survive a rollback, for diagnosing what failed |
| `spool`       | `/var/spool`           | Transient data                                      |
| `tmp`         | `/var/tmp`             | Temporary files                                     |
| `containers`  | `/var/lib/containers`  | Large container storage that changes often          |
| `flatpak`     | `/var/lib/flatpak`     | Keeps Flatpaks out of snapshots                     |
| `plasmalogin` | `/var/lib/plasmalogin` | Avoids login manager problems after a rollback      |
| `libvirt`     | `/var/lib/libvirt`     | VM disks stay out of snapshots and rollbacks        |

## 2. Install Fedora

The installer is Anaconda's Web UI. Changes made in its storage editor apply to the disk immediately.

1. Boot the USB drive in UEFI mode and choose **Install Fedora Linux**.
2. Choose the language and keyboard layout, then **Next**.
3. On **Installation Method**, check that **Destination** is the right disk. If it is not, use **Change destination**.
4. Do not choose **Use entire disk**. Open the ⋮ menu at the top right and choose **Launch storage editor**, then confirm **Launch storage editor** in the warning dialog.
5. On the disk's entry, open its ⋮ menu and choose **Create partition table**. Choose **GPT**, leave **Overwrite existing data with zeros** unchecked, and choose **Initialize**. This erases every partition on the disk.
6. On the free space entry, open its ⋮ menu and choose **Create partition**, then create the ESP:
   - Name: `ESP`
   - Mount point: `/boot/efi`
   - Type: EFI system partition
   - Size: `1.0737 GB`, which the installer shows in decimal; it is 1 GiB
   - Leave overwrite unchecked, then **Create**.
7. Create the btrfs partition the same way:
   - Name: `FEDORA`
   - Mount point: empty
   - Type: BTRFS
   - Size: the remaining free space
   - Encryption: none
   - Leave overwrite unchecked, then **Create**.
8. On the top-level btrfs entry the installer created, open its ⋮ menu and choose **Create subvolume**. Create `root` with mount point `/`.
9. Create the other subvolumes the same way, each with its mount point from the table in section 1: `home`, `opt`, `cache`, `log`, `spool`, `tmp`, `containers`, `flatpak`, `plasmalogin`, and `libvirt`.
10. Review the layout and choose **Return to installation**. The installer validates the layout and lists the mount points. Choose **Continue**.
11. Choose **Next**, review the summary, and choose **Install**.
12. When the install finishes, choose **Exit to Live Desktop** and restart.
13. On first boot, the setup wizard asks for Wi-Fi, the user account, and the hostname. Create the user `sean`, so that UID 1000 matches the playbooks' `uid`, and give the host its name from the playbook, such as `x1carbon18`: ansible-pull picks the playbook by `hostname --short`.

An install without KDE's or GNOME's setup wizard has to do those two steps by hand: set the hostname with `sudo hostnamectl set-hostname NAME`, and connect to Wi-Fi as the README's WiFi Setup section describes.

## 3. Post-install configuration

### Check the layout

```sh
sudo btrfs filesystem show /
lsblk -p
sudo btrfs subvolume list /
findmnt -t btrfs -o TARGET,SOURCE,OPTIONS
```

- `btrfs filesystem show` lists the filesystem with the label `FEDORA` on `/dev/nvme0n1p2`.
- `lsblk` shows `/dev/nvme0n1p1` at `/boot/efi` and `/dev/nvme0n1p2` at every subvolume's mount point.
- `btrfs subvolume list` shows the 11 subvolumes from section 1, plus `var/lib/machines` and `var/lib/portables`, which systemd creates itself.
- `findmnt` shows `compress=zstd:1` on every btrfs mount. Fedora 45's installer adds it, even to a custom layout; SysGuides' Fedora 44 guide had to add it to `/etc/fstab` by hand.

### Update and reboot

Bring the system up to date, so the first playbook run starts from current packages:

```sh
sudo dnf upgrade --refresh -y
sudo reboot
```

### Create the nested home subvolumes

btrbk snapshots `/home` every hour and keeps the snapshots for 4 weeks. A subvolume nested inside `/home/sean` is left out of those snapshots: it appears in them as an empty directory. Nest the directories whose contents change often and can be downloaded or synced again, so they do not fill the snapshots, and the ones that should not be kept in snapshots at all:

- `~/.cache`: caches, the largest source of churn.
- `~/.config/google-chrome`: Chrome's profile. Its Service Worker caches and IndexedDB change by hundreds of MB a week, and Chrome's sync restores the rest.
- `~/.var/app/org.mozilla.firefox`: Firefox's profile and cache. Firefox is a Flatpak, and Firefox Sync restores the profile.
- `~/.local/share/claude`: Claude Code's versions, which it updates itself, often every day.
- `~/.local/share/containers`: rootless Podman's images and containers, which churn whenever an image is pulled.
- `~/Downloads`: downloads, which can be fetched again or are moved somewhere else once kept.
- `~/.local/share/Trash`: deleted files. Without its own subvolume, a file emptied from the Trash keeps its space in the snapshots for 4 weeks.
- `~/.ssh`: SSH keys and configuration, kept out of the snapshots so that a key that is deleted or replaced is gone. The snapshots are no backup of the keys, so keep each private key somewhere else too, such as 1Password or the repository it belongs to.
- `~/Games` and `~/.local/share/Steam`: games, which can be downloaded again. They are created on every host, even one that does not play games yet, so that a later Steam or Heroic install lands in them.

A nested subvolume counts as a separate device, so moving a file into or out of one copies it rather than renaming it. Because the Trash is nested, deleting a file to the Trash from anywhere in the home directory copies it into the Trash, which takes a while for a large file; `Shift+Delete` deletes a file without the Trash.

desktop25 also nests `~/.mozilla`, which is unused since Firefox became a Flatpak.

Each subvolume must exist before the directory fills, since the playbook and the KDE session create most of them. The KDE session uses `~/.cache` and the Trash while it runs, so create the subvolumes from a text console before logging in to KDE:

1. At the login screen, press Ctrl+Alt+F3 and log in as `sean`.
2. List the directories to nest:

   ```sh
   dirs=(
       ~/.cache
       ~/.config/google-chrome
       ~/.var/app/org.mozilla.firefox
       ~/.local/share/claude
       ~/.local/share/containers
       ~/Downloads
       ~/.local/share/Trash
       ~/.ssh
       ~/Games
       ~/.local/share/Steam
   )
   ```

3. Create the subvolumes. For a directory that already exists, the loop moves it aside, creates the subvolume, copies the contents back with reflinks, which share the data rather than duplicate it, and deletes the old directory. `chmod 0700` keeps `~/.ssh` private when it did not exist before, since a new subvolume gets its mode from the umask, usually 0755. `restorecon` gives each subvolume the SELinux label its path should have.

   ```sh
   for dir in "${dirs[@]}"; do
       if [ -e "$dir" ]; then
           mv "$dir" "$dir.old"
       fi
       mkdir -p "$(dirname "$dir")"
       btrfs subvolume create "$dir"
       if [ -e "$dir.old" ]; then
           cp -a --reflink=always "$dir.old/." "$dir/" && rm -rf "$dir.old"
       fi
   done
   chmod 0700 ~/.ssh
   sudo restorecon -RF "${dirs[@]}"
   ```

4. Check that each one is a subvolume and that no `.old` directory is left:

   ```sh
   sudo btrfs subvolume list / | grep home/sean/
   for dir in "${dirs[@]}"; do ls -d "$dir.old"; done
   ```

   The subvolume list shows every directory in `dirs`, and `ls` reports that none of the `.old` directories exist.

5. Log out with `exit`, press Ctrl+Alt+F1 or Ctrl+Alt+F2 to return to the login screen, and log in to KDE.

## 4. Apply the playbook

These steps run once, before Ansible is on the host. After the first run, the `ansible_pull` role keeps ansible-core at its pinned minor version and runs the playbook from a systemd timer. The README's Getting Started section explains why ansible-core comes from pip and why everything runs as root.

```sh
rm ~/.bashrc # the cli role replaces it with a link to dotfiles/bash/.bashrc
sudo dnf install python3-libdnf5 python3-pip git wget hostname
sudo git clone https://github.com/seantwie03/homelab-automation.git /opt/homelab-automation
version=$(sed -n 's/^ansible_pip_version: "\(.*\)"$/\1/p' /opt/homelab-automation/roles/system/ansible_pull/defaults/main.yml)
sudo python3 -m pip install "ansible-core~=$version"
sudo ansible-galaxy collection install -r /opt/homelab-automation/collections/requirements.yml -p /usr/share/ansible/collections
sudo ansible-pull \
    --limit localhost \
    --directory /opt/homelab-automation \
    --url https://github.com/seantwie03/homelab-automation.git \
    $(hostname --short).yml
```

ansible-core is installed at the minor version the `ansible_pull` role pins, `ansible_pip_version` in its `defaults/main.yml`. The role's first task installs that version too, and if the two differed, pip would replace ansible-core underneath the running `ansible-pull`, whose next task then fails with "Module result deserialization failed: No start of json char found". Run the playbook again if that happens: the second run starts on the pinned version.

`/opt` is its own subvolume, so the clone in `/opt/homelab-automation` keeps uncommitted changes when the system rolls back.

## What the playbook does

The rest of SysGuides' post-install script is in the playbook, so every host gets it on each run and odroidh3plus and desktop25, which were set up by hand, converge on the same configuration:

- The `btrfs` role installs Snapper, creates its `root` configuration, and sets `ALLOW_USERS`, `SYNC_ACL=yes`, `TIMELINE_CREATE=no`, `NUMBER_LIMIT=35`, and `NUMBER_LIMIT_IMPORTANT=5`. It enables `snapper-cleanup.timer`, which prunes the snapshots that `ansible-pull.service` and `dnf5-automatic.service` take, and installs Btrfs Assistant on graphical systems.
- The `btrfs` role builds grub-btrfs from a pinned release, sets Fedora's GRUB 2 paths in its configuration, and enables `grub-btrfsd.service`, which adds Snapper's snapshots to the GRUB menu.
- The `btrfs` role creates two more top-level subvolumes, `srv-s` for source code and `srv-u` for org files, and mounts them at `/srv/s` and `/srv/u`.
- The `cli` role sets git to push to GitHub over SSH.

The `btrfs` role's [README](../roles/system/btrfs/README.md) describes these, and how to roll back.

Left out on purpose:

- **Snapper's `home` configuration:** btrbk snapshots `/home` every hour.
- **The libdnf5 actions and SysGuides' scripts** (`libdnf5-plugin-actions`, `snapper.actions`, `/usr/local/bin/snapper-*.sh`): replaced by the snapshots around `ansible-pull.service` and `dnf5-automatic.service`. A manual `dnf install` takes no snapshot; take one by hand before a risky change.
- **The edit to `/etc/updatedb.conf`:** the `cli` role already keeps `.snapshots` out of the locate database.
- **Compression in `/etc/fstab`:** Fedora 45's installer already adds `compress=zstd:1`.
- **The guide's section 6, upgrading from Fedora 42 or 43,** and its switch from SDDM to Plasma Login Manager: they apply to upgraded systems, not fresh installs.
