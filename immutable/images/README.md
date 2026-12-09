# Images

Bootable container images for bootc hosts. A host boots one of these images, then configures everything outside it with ansible-pull. See the [architecture](../docs/architecture.md) for what belongs in an image.

## Layout

- `Containerfile.<flavor>`: one per image, such as `Containerfile.kde` for `workstation-kde`.
- `scripts/`: the build steps the Containerfiles run, one shell script each.
- `keys/`: signing keys of the package repositories and release packages the scripts install from.
- `kickstart/`: one kickstart per host, `<host>.ks`, which installs the host on its hardware or as a VM.
- `hosts.toml`: the hosts a VM can stand in for, with each host's flavor and VM resources.

## Contents

Each image starts from a Fedora base pinned to a major version by the `FEDORA_MAJOR_VERSION` build argument, then adds:

- `/opt` as a directory in the image, as fedora-bootc ships it. Kinoite links `/opt` to `/var/opt`, which bootc copies only at install, so `scripts/opt.sh` replaces the link. Packages that install to `/opt` then update with the image, and `/opt` is read-only on a running host.
- The Ansible bootstrap. `ansible-core` and the collections come from Fedora packages, which install collections to `/usr/share/ansible/collections`. ansible-pull runs on first boot with no network installs, and both update with the base image.
- Command-line tools every host uses that have no release build a runtime role could install instead, or that are fine at whatever version Fedora packages, such as Emacs, `wget`, `7z`, `fd`, `bat`, `ripgrep`, `fzf`, `gcc`, `inotify-tools`, and `plocate`. Each image build keeps them current, with no version to bump. Tools whose version matters, such as Neovim, are pinned downloads in `/usr/local` that the `cli` role installs (D4). `systemd-tmpfiles` creates `plocate`'s database directory under `/var` at boot.
- btrbk and btrfsmaintenance, which the `btrfs` role configures for hourly snapshots of `home` and a monthly scrub. `scripts/base.sh` installs them without weak dependencies: btrbk's, `mbuffer` and `pv`, serve only sending snapshots to backup targets, which no host has.
- libvirt and QEMU, for the `libvirt` role's virtual machines and for imgman, which every host runs. `scripts/virtualization.sh` installs libvirt with QEMU, OVMF, and swtpm, `virt-install`, the Python bindings `start-latest-snapshot` and `community.libvirt` use, and `xorriso`, which imgman reads the installer ISO with. Fedora's presets enable libvirt's modular daemons' sockets. The script generates `/usr/lib/tmpfiles.d/virtualization-var.conf` from the directories the packages create under `/var`, so `systemd-tmpfiles` creates them at boot with the same owners and modes, and turns off copy-on-write for `/var/lib/libvirt/images` while it is empty. Graphical images also run `scripts/virt-viewer.sh`, for imgman's `machine gui`.
- Tailscale. The `tailscale` role enables and configures it, and `systemd-tmpfiles` creates its state and cache directories under `/var` at boot.
- The 1Password app and CLI, described under [1Password](#1password).
- Google Chrome, described under [Google Chrome](#google-chrome).
- Zoom, described under [Zoom](#zoom).
- No Firefox package. `scripts/remove-firefox.sh` removes Kinoite's, and the `gui` role installs Mozilla's own build from Flathub, `org.mozilla.firefox`, the desktop entry Fedora's default browser settings already name.
- Fonts that web pages name without serving them, so the pages render as designed: Cascadia Mono, Roboto, and Lato. `scripts/fonts.sh` installs them on graphical images. Fonts a role needs at a pinned version, such as the terminal's, come from the `fonts` role.
- Staged OS updates. `bootc-fetch-apply-updates.timer` is enabled, with a drop-in that runs `bootc upgrade` without `--apply`: it downloads a newer image and stages it an hour after boot and every 8 hours, and the host boots into it at the next reboot you do. Nothing reboots the host on its own.

## Changing an image

- Put build logic in `scripts/*.sh`. Containerfiles stay thin: each step copies one script and runs it.
- Start scripts with `set -euo pipefail`, indent them with 4 spaces, and keep them ShellCheck clean, with the ShellCheck that the repository's `mise.toml` pins. In a new checkout, run `mise trust` once and `mise install`, then:

  ```sh
  shellcheck images/scripts/*.sh
  ```

- Pin base images to a Fedora major version through `FEDORA_MAJOR_VERSION`. Never build from `:latest`.
- Leave `/var` and `/run` empty. bootc copies the image's `/var` only at install, so anything left there never reaches upgraded hosts. Every Containerfile ends with `RUN bootc container lint --fatal-warnings`, which fails the build on leftovers and on any other lint warning. If a base image update introduces a warning you can't fix, skip that lint with `--skip NAME` and a comment explaining why. `bootc container lint --list` lists the lints.
- To add a package repository with a signing key, check the key into `images/keys/`, install it under `/etc/pki/rpm-gpg/`, import it from that file, verify its full fingerprint, and keep `gpgcheck` enabled. Document how to rotate the key in this README.
- To add an Ansible collection a role needs, add its `ansible-collection-*` package to `scripts/ansible.sh`. It installs `ansible.posix` and `community.general`.
- After every change, build the image with `imgman image build`, which also runs the lint. Before committing, test it in VMs with `imgman test image --all`, which installs a host's disk again only if the image or the host's kickstart changed. See [imgman](../imgman/README.md).

## 1Password

`scripts/onepassword.sh` installs the 1Password app and CLI from 1Password's repository, to `/opt/1Password`, then adapts what their install scripts assume about a writable system:

- They create the `onepassword`, `onepassword-cli`, and `onepassword-mcp` groups for their setgid helpers. The script creates them first with fixed system IDs 450 to 452, below Fedora's dynamically allocated system groups and below regular users, and declares the same IDs in `sysusers.d`. Their polkit policy names the users allowed to authorize the CLI and SSH agent. The script names UID 1000, every host's user.

The repository's signing key is `keys/1password.asc`. The script verifies its fingerprint before importing it. If 1Password rotates the key, the build fails until it is updated:

```sh
curl -fsSL https://downloads.1password.com/linux/keys/1password.asc \
    -o images/keys/1password.asc
gpg --show-keys --with-fingerprint images/keys/1password.asc
```

Check the new fingerprint against 1Password's published one, then set `fingerprint` in `scripts/onepassword.sh` to it, with no spaces.

## Google Chrome

`scripts/google-chrome.sh` installs Google Chrome from Google's repository, to `/opt/google`. Graphical images run the script; a headless image leaves it out.

The repository's signing key is `keys/google.asc`. The script verifies its fingerprint before importing it. If Google rotates the key, the build fails until it is updated:

```sh
curl -fsSL https://dl.google.com/linux/linux_signing_key.pub \
    -o images/keys/google.asc
gpg --show-keys --with-fingerprint images/keys/google.asc
```

Check the new fingerprint against the one on Google's [Linux Software Repositories](https://www.google.com/linuxrepositories/) page, then set `fingerprint` in `scripts/google-chrome.sh` to it, with no spaces.

## Zoom

`scripts/zoom.sh` installs Zoom from its release RPM, to `/opt/zoom`. Zoom's programs look for their files under `/opt/zoom`, so it cannot run from `/usr/local` as a pinned release, which nixpkgs also works around by mounting it there. Graphical images run the script; a headless image leaves it out.

Zoom has no package repository, so the script pins a release by version and SHA-256 checksum, then checks the package's signature with Zoom's key, `keys/zoom.asc`, whose fingerprint it verifies before importing it. To update Zoom, find the latest release, then set `version` and `sha256` in `scripts/zoom.sh`:

```sh
curl -fsSI https://zoom.us/client/latest/zoom_x86_64.rpm | grep -i '^location'
curl -fsSL -o /tmp/zoom_x86_64.rpm https://zoom.us/client/VERSION/zoom_x86_64.rpm
sha256sum /tmp/zoom_x86_64.rpm
```

If Zoom signs a release with a new key, the build fails at the signature check until the key is updated:

```sh
curl -fsSL https://zoom.us/linux/download/pubkey -o images/keys/zoom.asc
gpg --show-keys --with-fingerprint images/keys/zoom.asc
```

Check the new fingerprint against the one on Zoom's [download page for Linux](https://zoom.us/download?os=linux), then set `fingerprint` in `scripts/zoom.sh` to it, with no spaces.

## Building

Run from the repository root. The build context is this directory:

```sh
podman build \
    -f images/Containerfile.kde \
    -t localhost/workstation-kde \
    images
```

`imgman image build` runs the same command.

## Hosts and kickstarts

`hosts.toml` lists the hosts imgman can run as VMs: each host's flavor, any data disks its kickstart must leave alone, and the VM's memory and vCPUs. Each host has one kickstart, `kickstart/<host>.ks`, which installs both its hardware and its VM. The kickstart's `%pre` reads `imgman.*` kernel arguments that point the install at the test registry, the VM's disk, and a throwaway LUKS passphrase; without them, as on hardware, it uses the host's published image and system disk, and Anaconda asks for the passphrase. Every kickstart's `%post` undoes what Anaconda does that does not suit a bootc host:

- It removes the `/` line from `/etc/fstab`. bootc mounts the composefs root from the kernel command line, and the line makes `systemd-remount-fs` fail.
- It removes Anaconda's `default.target` link to `multi-user.target`, so the image's `graphical.target` applies.
- It creates `/etc/plasma-setup-done`, so KDE's first-boot wizard does not run for the user the kickstart already created.

btrfs takes `compress` from the file system's first mount, the initramfs mounting root, so each kickstart puts `compress=zstd:1` in `rootflags` on the kernel command line, not in fstab.

## Testing in a VM

See [imgman](../imgman/README.md).
