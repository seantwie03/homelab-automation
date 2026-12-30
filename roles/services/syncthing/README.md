# Syncthing

Installs [Syncthing](https://syncthing.net/), which keeps folders identical on several devices, and runs it as a service of the user in `user`, also while that user is not logged in. The role opens Syncthing's ports in the firewall.

Which devices and folders are synced is set by hand in Syncthing's web interface, once per host. That configuration, with the key that identifies the host, is in `~/.local/state/syncthing`. A reinstalled host gets a new key, so pair it again and remove its old entry from the other devices.

## Role Variables

- `user` and `uid`: the user Syncthing runs as, from the playbook.
- `syncthing_folders`: the folders Syncthing may see, by absolute path. `/srv/u` by default, which the `btrfs` role creates. This role creates the ones in the user's home directory; others must exist already.
- `syncthing_ignore_patterns`: what Syncthing leaves alone in every folder, in the syntax of [`.stignore`](https://docs.syncthing.net/users/ignoring.html). agent-shell's transcripts by default.

## Ignored files

The role writes `syncthing_ignore_patterns` to `.stignore` in each folder. Syncthing does not sync that file, so a device that the role does not manage, such as a phone, has none, but a host that ignores a file never sends it there. A pattern added later does not delete copies that were already synced.

## Hardening

- **Sandbox:** the service sees only its own state and `syncthing_folders`. The rest of `/home` and `/srv` looks empty and read-only to it, so adding any other folder in the web interface fails instead of sharing it. To sync another folder, add it to `syncthing_folders` first. The settings are in `~/.config/systemd/user/syncthing.service.d/sandbox.conf`.
- **No network mounts:** the role fails if one of `syncthing_folders` is a network mount, since Syncthing would copy the server's files to every device.
- **No public servers:** `syncthing_options`, in `vars/main.yml`, turns off global discovery, relays, NAT traversal, crash reports, and usage reports. The role sets them again on every run.
- **Web interface password:** set by hand, as below. Without one, any user or program on the host can open the interface and change what is shared.

## Syncing away from home

Devices find each other on the LAN by themselves. Elsewhere they do not sync, and catch up when they are back. To sync sooner, turn on Tailscale on the device: it then reaches the server at the address set while pairing. The later a device syncs, the more likely that a file has changed on two devices, as Conflicts describes.

## Pairing devices

Each host's web interface is at <http://127.0.0.1:8384>, in a browser on that same host.

The server has no browser, so open its web interface from a workstation. On the workstation, run:

```sh
ssh -L 8385:127.0.0.1:8384 odroidh3plus
```

While that SSH session stays open, the server's web interface is at <http://127.0.0.1:8385> in the workstation's browser.

First, on each host, open Settings, then GUI, set a user and password, and save them in 1Password.

The always-on server is the hub. Every other device pairs only with it, not with each other, so a change goes from one device to the server and from there to the rest, which do not need to be on at the same time. While the server is down, nothing syncs; each device keeps its own copy and catches up later.

1. On the server, add a folder with the ID `org` and set its path to the one in `syncthing_folders`. Leave File Versioning off, since btrbk already snapshots it.
2. On the new workstation, choose Add Remote Device and enter the server's ID, which `syncthing device-id` prints on the server. Under Advanced, set Addresses to `dynamic, tcp://odroidh3plus:22000`: `dynamic` finds it on the LAN, and the name also works over Tailscale.
3. On the server, accept the new device, and share the `org` folder with it.
4. On the new device, accept the folder and set its path to the one in `syncthing_folders`. Syncthing suggests a different one. If the folder is shared through an ACL, as the `agent_user` role does with `/srv/u`, also turn on Ignore Permissions, under Advanced. Otherwise Syncthing sets each file's mode, which can take away the other user's write access.

### Moving a folder

Syncthing cannot change a folder's path, so remove the folder and add it again. Removing it deletes no files, on this device or any other.

1. Check that the web interface shows the folder as Up to Date, and close the programs that use its files.
2. Change `syncthing_folders`, and run the playbook. Syncthing then reports that the old path is missing, because its sandbox hides it, and syncs nothing.
3. In the web interface, choose the folder, then Edit, then Remove.
4. Choose Add Folder, and enter the same folder ID, `org`, and the new path. Under Sharing, check the server. Under Advanced, turn on Ignore Permissions if the folder is shared through an ACL, as above. The interface may not offer the folder by itself, as it does on a new device.
5. When it is Up to Date, compare the two directories, and delete the old one.

### Phones

Pair a phone the same way, with three differences:

- Set the server's address to `dynamic, tcp://192.168.0.149:22000`. An IP address works whatever DNS the phone uses, and also over Tailscale, since odroidh3plus advertises the LAN's subnet there.
- Turn off relays, global discovery, NAT traversal, and crash and usage reports in the phone's app, since the role cannot.
- To sync over mobile data with BasicSync, open Network Conditions and uncheck "Require unmetered network".

If BasicSync's web interface says that Syncthing is not listening on any address, a run condition has paused it: it neither accepts nor makes connections, whatever addresses are set. BasicSync's notification names the condition.

To hide BasicSync's persistent notification, open Android's Settings, then Apps, BasicSync, Notifications, and turn off "Persistent notification when started" and "Persistent notification when stopped". Syncthing keeps running. Leave the app's overall notification permission on, since it needs that to run reliably in the background, and leave the other alerts on, since they report failures and conflicts. To see why syncing is paused, turn "Persistent notification when stopped" back on.

## Conflicts

When two devices change a file before syncing, Syncthing keeps one version and saves the other beside it, as `NAME.sync-conflict-DATE-TIME-DEVICE.org`. Merge what is missing into the file, then delete the conflict copy.
