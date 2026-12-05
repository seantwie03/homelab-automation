#!/usr/bin/env bash
# Installs Zoom from its release RPM, to /opt/zoom. Zoom's programs look for
# their files there, so it cannot run from /usr/local as a pinned release, and
# Zoom has no package repository: the version and checksum below choose the
# release, and the signature shows that Zoom built it.
set -euo pipefail

version=7.2.5.6661
sha256=2659f4afa8eee31357aed88dcb2f5596983e3e2d19d38f25d0cde6b96474a186
key=/etc/pki/rpm-gpg/RPM-GPG-KEY-zoom
fingerprint=84C365D6CC9A4886CA926BCC4F2197399706AC24

install -m 0644 /tmp/keys/zoom.asc "$key"
# /root links to /var/roothome, which an image build lacks, so gpg gets a
# throwaway home for reading the key.
gnupghome=$(mktemp -d)
actual=$(GNUPGHOME="$gnupghome" gpg --show-keys --with-colons "$key" |
    awk -F: '/^fpr/ { print $10; exit }')
rm -rf "$gnupghome"
if [ "$actual" != "$fingerprint" ]; then
    echo "Zoom's key has fingerprint $actual, expected $fingerprint" >&2
    exit 1
fi
rpm --import "$key"

download=$(mktemp -d)
package="$download/zoom_x86_64.rpm"
curl --fail --silent --show-error --location --retry 3 --output "$package" \
    "https://zoom.us/client/$version/zoom_x86_64.rpm"
echo "$sha256  $package" | sha256sum --check --quiet
rpmkeys --checksig "$package"
dnf install -y "$package"
dnf clean all
rm -rf "$download"

# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf /run/dnf
