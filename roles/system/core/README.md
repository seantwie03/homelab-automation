# Core

Installs baseline utilities expected on managed Fedora and RHEL systems.

This role installs downloader tools, archive tools, Ansible module
prerequisites, `usbutils`, `kitty-terminfo`, and Intel CPU microcode where
applicable.

It also publishes `is_graphical_system`, which is true when `/etc/systemd/system/default.target`, or `/usr/lib/systemd/system/default.target` without it, points at `graphical.target`. Other roles can use this fact to gate graphical-only packages. The role reads the links rather than `systemctl get-default`, which reports `system-update.target` while an offline update is staged for the next reboot.

On Intel x86_64 systems, installing or updating `microcode_ctl` notifies the handler that rebuilds the current kernel initramfs.

It also keeps the user's home directory, `/home/<user>`, at mode `0700`, owned by the user, as Fedora creates it. Roles create the directories they need inside it with `0700` too, so a home's contents stay private even if the home directory is ever opened to other users.
