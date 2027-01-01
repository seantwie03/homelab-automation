#!/bin/bash
# Creates empty stand-ins for the data that odroidh3plus has in /srv, which its
# playbook expects, and keeps ES-DE from starting. vm-test.py bootstrap runs this
# as root in the VM.
set -euo pipefail

emulation=/srv/tier2/emulation
# The systems in the retrogaming role's tasks.
systems=(atari2600 gb gba gbc gamegear genesis n64 nds neogeo nes psp psx sega32x snes)

install -d -o sean -g sean /srv/tier1 /srv/tier1/docs /srv/tier1/docs/org
install -d -m 2775 -g games /srv/tier2 "$emulation" "$emulation"/{roms,bios,saves,media}
for system in "${systems[@]}"; do
    install -d -m 2775 -g games "$emulation/roms/$system"
    gamelist=$emulation/roms/$system/gamelist.xml
    [ -e "$gamelist" ] || echo '<?xml version="1.0"?><gameList />' >"$gamelist"
done

# The automatic login on tty1 starts ES-DE, which keeps both of the VM's
# processors busy, since it has no graphics card.
install -d /etc/systemd/system/getty@tty1.service.d
printf '[Unit]\nConditionVirtualization=no\n' >/etc/systemd/system/getty@tty1.service.d/99-skip-in-vm.conf
systemctl daemon-reload
