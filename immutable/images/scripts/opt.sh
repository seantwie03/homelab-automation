#!/usr/bin/env bash
# Makes /opt a directory in the image, as fedora-bootc ships it. Kinoite links
# /opt to /var/opt, which bootc copies only at install, so a package that
# installs to /opt would never update. As part of the image, /opt updates with
# it and is read-only on a running host, like /usr. Nothing in the base image
# recreates the link: rpm-ostree's tmpfiles only create the /var/opt
# directory.
set -euo pipefail

if [ -L /opt ]; then
    rm /opt
    mkdir -m 0755 /opt
fi
