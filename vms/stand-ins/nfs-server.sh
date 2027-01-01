#!/bin/bash
# Makes a workstation's VM its own NFS server, in place of odroidh3plus, which VMs
# cannot reach. The network_storage role's capability test mounts its shares.
# vm-test.py bootstrap runs this as root in the VM.
set -euo pipefail

dnf install --assumeyes --quiet nfs-utils

# The real server also treats every client user as sean.
for share in /srv/tier1 /srv/tier2; do
    install -d -o sean -g sean "$share"
    echo "$share 127.0.0.1(rw,all_squash,anonuid=1000,anongid=1000)"
done >/etc/exports.d/stand-in.exports

# Only this exact name. The others in the search domain still come from NextDNS.
grep -q ' odroidh3plus$' /etc/hosts || echo '127.0.0.1 odroidh3plus' >>/etc/hosts

# In this order, since nfs-mountd fails to start before the first exportfs.
exportfs -r
systemctl enable --now nfs-server.service nfs-mountd.service
