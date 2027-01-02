#!/usr/bin/env bash
# Collects, without changing anything, the facts about this host that a
# kickstart rebuild needs, into FILE: how Anaconda installed it, its disks and
# file systems, Snapper and grub-btrfs, its firmware and GPU, and its
# repositories and user-installed packages. Password hashes are redacted.
set -uo pipefail

if [ "$(id -u)" -ne 0 ]; then echo "this script must be run as root" >&2; exit 1; fi
out=${1:?usage: collect-host-facts.sh FILE}

section() { printf '\n===== %s\n' "$1"; }
run() {
    section "$*"
    "$@" 2>&1
}
# shellcheck disable=SC2016 # the $ signs are sed's, not the shell's
redact() { sed -E 's/(--(password|passphrase)=)[^ ]+/\1REDACTED/g; s/\$(y|[0-9][a-z]?)\$[^ ]+/REDACTED/g'; }

{
    section "host"
    hostname
    date --iso-8601=seconds
    grep -E '^(PRETTY_NAME|VARIANT_ID)=' /etc/os-release
    rpm -qa 'fedora-release*' | sort
    run systemctl get-default

    section "/root/anaconda-ks.cfg"
    ls -l --time-style=long-iso /root/anaconda-ks.cfg 2>&1
    redact </root/anaconda-ks.cfg 2>&1

    run lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,PARTLABEL,PARTTYPENAME,MOUNTPOINTS
    section "/dev/disk/by-id, whole disks"
    for link in /dev/disk/by-id/*; do
        case $link in *-part[0-9]*) continue ;; esac
        echo "${link##*/} -> $(readlink -f "$link")"
    done
    run cat /etc/fstab
    run findmnt --real --list -t btrfs,vfat -o TARGET,SOURCE,OPTIONS

    # Every subvolume of each btrfs file system, nested ones included.
    findmnt --real --list -t btrfs -n -o UUID,TARGET | sort -u -k1,1 |
        while read -r _ target; do
            run btrfs filesystem show "$target"
            run btrfs filesystem df "$target"
            run btrfs subvolume get-default "$target"
            run btrfs subvolume list "$target"
        done

    run snapper list-configs
    for config in /etc/snapper/configs/*; do
        [ -e "$config" ] || continue
        section "$config"
        grep -v -E '^(#|$)' "$config"
        section "snapper -c $(basename "$config") list, last 5"
        snapper -c "$(basename "$config")" list 2>&1 | tail -n 5
    done
    run rpm -q snapper grub-btrfs btrfs-assistant inotify-tools libdnf5-plugin-actions \
        python3-dnf-plugin-snapper btrbk btrfsmaintenance
    section "dnf actions and SysGuides scripts"
    ls -l /etc/dnf/libdnf5-plugins/actions.d/ /usr/local/bin/snapper-* 2>&1
    cat /etc/dnf/libdnf5-plugins/actions.d/*.actions 2>&1
    section "snapshot units"
    for unit in grub-btrfsd.service snapper-timeline.timer snapper-cleanup.timer \
        snapper-boot.timer btrbk.timer btrfs-scrub.timer; do
        echo "$unit: $(systemctl is-enabled "$unit" 2>&1)"
    done
    section "/etc/default/grub"
    grep -v -E '^(#|$)' /etc/default/grub
    run ls /etc/grub.d/

    run mokutil --sb-state
    run efibootmgr
    section "GPU"
    lspci -nn | grep -E 'VGA|3D|Display'
    lsmod | grep -E '^(nvidia|amdgpu|i915|xe|nouveau) '

    run dnf repolist --enabled
    run dnf copr list
    section "dnf environment and group list --installed"
    dnf environment list --installed 2>&1
    dnf group list --installed 2>&1
    section "dnf repoquery --userinstalled"
    dnf repoquery --userinstalled --qf '%{name}\n' 2>&1 | sort -u
    run flatpak list --system --app --columns=application

    # The state a fresh install is compared on: what is installed and enabled,
    # and what fails.
    section "systemctl --failed"
    systemctl --failed --no-legend --plain
    section "errors this boot, by unit"
    journalctl -b -p err --no-pager -o export 2>/dev/null |
        sed -n -E 's/^(_SYSTEMD_UNIT|SYSLOG_IDENTIFIER)=//p' | sort | uniq -c | sort -rn | head -n 30
    section "systemctl list-unit-files --state=enabled"
    systemctl list-unit-files --state=enabled --no-legend --plain | awk '{print $1}'
    section "rpm -qa"
    rpm -qa --qf '%{NAME}\n' 2>/dev/null | sort -u
} | redact >"$out"

chown "${SUDO_USER:-root}:" "$out"
chmod 0600 "$out"
echo "wrote $out"
