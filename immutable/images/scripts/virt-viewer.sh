#!/usr/bin/env bash
# Installs virt-viewer, whose remote-viewer opens a VM's display for imgman's
# machine gui. Graphical images run this script after virtualization.sh,
# which installs the QEMU SPICE support remote-viewer connects to.
set -euo pipefail

dnf install -y virt-viewer
dnf clean all
# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf /run/dnf
