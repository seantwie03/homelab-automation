#!/usr/bin/env bash
# Installs the command-line tools and services every host uses that the base
# image lacks: tools with no release build a runtime role could install
# instead, and tools fine at whatever version Fedora packages, which each image
# build keeps current. Runtime roles enable and configure the services.
set -euo pipefail

# gcc links Rust programs and compiles Neovim's tree-sitter parsers
# Neovim's LSP client watches files with inotify-tools' inotifywait
# the cli role configures plocate's updatedb timer.
# fzf's package installs its completion in /etc/bash_completion.d, so its **
# trigger loads with every shell.
# Emacs has no release build; the cli role configures it.
dnf install -y \
    wget2-wget \
    7zip \
    kitty-terminfo \
    tailscale \
    gcc \
    inotify-tools \
    plocate \
    fd-find \
    bat \
    ripgrep \
    fzf \
    emacs
# Every host keeps its data on btrfs. The btrfs role configures btrbk's
# snapshots and btrfsmaintenance's monthly scrub. Weak dependencies are left
# out: btrbk's are mbuffer and pv, which only its send and receive to backup
# targets use, and no host has one.
dnf install -y --setopt=install_weak_deps=False \
    btrbk \
    btrfsmaintenance
dnf clean all
# tailscale ships its state and cache directories under /var, which bootc
# copies only at install, so systemd-tmpfiles creates them at boot instead.
rm -rf /var/lib/tailscale /var/cache/tailscale
cat >/usr/lib/tmpfiles.d/tailscale-var.conf <<'CONF'
d /var/lib/tailscale 0700 root root -
d /var/cache/tailscale 0700 root root -
CONF
# plocate ships its database directory and the cache tag that tells backup
# tools to skip it under /var, so systemd-tmpfiles creates both at boot.
rm -rf /var/lib/plocate
cat >/usr/lib/tmpfiles.d/plocate-var.conf <<'CONF'
d /var/lib/plocate 0755 root root -
f /var/lib/plocate/CACHEDIR.TAG 0644 root root - Signature: 8a477f597d28d172789f06886806bc55\n# This file is a cache directory tag created by plocate.\n# For information about cache directory tags, see:\n#\thttps://bford.info/cachedir/\n
CONF
# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf \
    /run/dnf
