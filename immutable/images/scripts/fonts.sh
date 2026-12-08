#!/usr/bin/env bash
# Installs fonts that web pages name in their CSS without serving them, so the
# pages render in the font they ask for instead of a substitute. Graphical
# images run this script.
set -euo pipefail

# Cascadia Mono is Stack Overflow's code font. Roboto comes before Helvetica
# and Arial in many sites' system font stacks, for Linux and Android, such as
# dev.to, Wikipedia, and Reddit. Saved Red Hat Training pages name Lato and
# Roboto.
dnf install -y \
    cascadia-mono-fonts \
    google-roboto-fonts \
    lato-fonts
dnf clean all
# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf /run/dnf
