#!/usr/bin/env bash
# Installs Google Chrome from Google's repository, to /opt/google.
set -euo pipefail

key=/etc/pki/rpm-gpg/RPM-GPG-KEY-google
fingerprint=EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796

install -m 0644 /tmp/keys/google.asc "$key"
# /root links to /var/roothome, which an image build lacks, so gpg gets a
# throwaway home for reading the key.
gnupghome=$(mktemp -d)
actual=$(GNUPGHOME="$gnupghome" gpg --show-keys --with-colons "$key" | awk -F: '/^fpr/ { print $10; exit }')
rm -rf "$gnupghome"
if [ "$actual" != "$fingerprint" ]; then
    echo "Google's key has fingerprint $actual, expected $fingerprint" >&2
    exit 1
fi
rpm --import "$key"
cat >/etc/yum.repos.d/google-chrome.repo <<CONF
[google-chrome]
name=Google Chrome
baseurl=https://dl.google.com/linux/chrome/rpm/stable/x86_64
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file://$key
CONF

dnf install -y google-chrome-stable
dnf clean all

# The package's install script rewrites the repository file with a remote key,
# and hosts never install packages, so it goes.
rm -f /etc/yum.repos.d/google-chrome.repo
# bootc copies /var from the image only on first install, so leave nothing
# there or in /run.
rm -rf /var/log/dnf5.log /var/cache/libdnf5 /var/cache/ldconfig /var/lib/dnf /run/dnf
