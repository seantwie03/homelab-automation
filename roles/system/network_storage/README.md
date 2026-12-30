# Network Storage

This role sets up remote NFS shares on a client machine.

NFS shares are mounted only on request, so an unreachable server never blocks boot or a program that looks at the path. Until a share is mounted, its mount point is an empty directory. Members of `network_share_group` mount and unmount one without `sudo`:

```sh
mount /srv/nfs/tier1
umount /srv/nfs/tier1
```

Only root and members of `network_share_group` can enter `/srv/nfs`. The role adds `user` to that group; add another user to give them access too. A new membership takes effect at the next login. The server may map every client user to one user of its own (`all_squash`), so without that directory every local user could read and write the shares. A user outside the group can still run `mount` on a share, because the `user` mount option allows it, but cannot see into it. Unmounting it then takes `sudo`.

A share stays mounted until it is unmounted or the host shuts down. If the server stops answering, programs using the share, and any that check every mount, such as `df`, freeze for a minute or more per request, then get a "timed out" error (`softerr`) instead of waiting forever. Unmount the shares before leaving the LAN; `sudo umount -l /srv/nfs/tier1` detaches one that is stuck. A write interrupted that way can leave a damaged file, so do not keep git repositories on these shares. Programs cannot be run from a share, since the `user` option implies `noexec`.

Never automount a bind mount whose source is a directory on an NFS share, as this role once did for `~/u`: systemd's main process checks the source itself, so when the server is unreachable, all of systemd freezes, and `systemctl` and new logins hang until the server is back.

The `ansible.posix` collection must be available.

## Role Variables

`user`: The username of the local user who will own the files in the mounted shares.

`network_share_group` / `network_share_gid`: Group name and GID created on the client to match server-side share permissions. The `user` is added to this group automatically.

`nfs_mount_root`: The directory that holds the mount points, `/srv/nfs` by default. Only root and `network_share_group` can enter it.

`nfs_mounts`: List of NFS shares to mount on request. Each entry requires:
- `server`: Hostname or IP of the NFS server.
- `remote_path`: Absolute path of the export on the server.
- `local_subdir`: Name of the directory to mount it on, inside `nfs_mount_root`.

`samba_mounts` *(disabled)*: List of CIFS shares. Currently commented out. Each entry requires `server` and `share`.

## Example Playbook

```yml
---
- name: Mount network storage
  hosts: desktops
  become: true

  vars:
    user: sean
    uid: 1000

  roles:
    - role: network_storage
      vars:
        nfs_mounts:
          - server: odroidh3plus
            remote_path: /srv/tier1
            local_subdir: tier1
          - server: odroidh3plus
            remote_path: /srv/tier2
            local_subdir: tier2
```
