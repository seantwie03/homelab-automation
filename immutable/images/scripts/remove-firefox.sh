#!/usr/bin/env bash
# Removes Kinoite's Firefox package. The gui role installs Mozilla's own build
# from Flathub instead, as org.mozilla.firefox, the desktop entry Fedora's
# default browser settings already name, so it becomes the default browser.
set -euo pipefail

dnf remove -y firefox firefox-langpacks
dnf clean all
# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf /run/dnf
