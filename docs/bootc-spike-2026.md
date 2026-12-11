# The bootc spike, 2026

From late 2026, this repository tried moving the homelab from standard Fedora to bootc, where each host boots a container image and Ansible manages only what the image does not. The spike got x1carbon18 running from its own image, with Secure Boot, LUKS2 unlocked by TPM2 + PIN, staged OS updates, and every one of its roles ported except `network_storage`. That experience led to the decision, on 2026-12-10, to keep the homelab on standard Fedora, and to carry the spike's improvements into it. [`post-bootc-spike-plan.md`](../post-bootc-spike-plan.md) is the plan for that.

This document records what was built, what was learned, why the spike ended, and how to pick it up again in a couple of years. Everything it describes stays readable at two tags:

- [`bootc-spike-2026`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026) (commit `dd6fba5`, 2026-12-10): the spike's final state, with everything under [`immutable/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable): the images, the kickstarts, imgman, the overlay roles, the plan, and the assessment. Links in this document point at this tag unless they say otherwise.
- [`bootc-spike-2026-planning`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026-planning) (commit `35aefb3`, 2026-09-26): the early planning on the `immutable` branch, before the work moved to `main`.

## Summary

- **Goal:** transactional OS updates and rollback, clean desktop switching, practice with RHEL 10's image mode, and everyday tools without Toolbx, Distrobox, or Homebrew.
- **Built:**
  - a KDE workstation image on Fedora Kinoite 44, published to GHCR;
  - a kickstart per host;
  - imgman, a tool that installs each host into a VM with its own kickstart and tests the image and the playbook there;
  - an overlay of rewritten roles under `immutable/`, with install rules deciding where each program lives.
- **Reached:**
  - x1carbon18 installed from its image on 2026-11-27 and 2026-11-28, and running its ported roles through ansible-pull;
  - desktop22, desktop25, and odroidh3plus untouched;
  - 96 of the plan's 168 items still open, most of them the NVIDIA image, CI publishing, the server image, and three cutovers.
- **Ended because:** on workstations whose software changes often, every program costs either deliberation, to keep it out of the image, or an image change, with its build, VM tests, download, and reboot of every host. The install rules only chose which way each program paid. Adding software, which used to be one `package:` task, stopped being fun.
- **Carries forward:** the rewritten roles, a VM of every host to test changes in, capability tests, CI, and staged updates that install at a reboot, all on standard Fedora.

## Why it started

The plan's [goals](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md#goal):

- Transactional OS updates and rollback, replacing Btrfs and Snapper root rollback, which restores a file system state rather than a known build.
- Desktop changes by switching images, without leftover packages. Desktop hopping, roughly every six months, leaves a standard install cluttered.
- Hands-on practice with the image-mode workflow of RHEL 10, which the IT-230 course teaches in RH134's chapter on image-based RHEL.
- Everyday CLI tools available directly, without Toolbx, Distrobox, or Homebrew.

[Decision D1](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/architecture.md#d1-bootable-container-images-with-runtime-ansible) chose bootc images with runtime Ansible. It rejected standard Fedora with Snapper, for its drift and file-system-level rollback; stock Fedora Atomic with rpm-ostree layering, for per-host state outside the repository; and Universal Blue's images, such as Aurora and Bazzite, for giving less control and no practice building images. The [original plan](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/original-plan.md) records the first version of the design.

## What was built

### Two layers and an overlay

Each host boots an image that owns `/usr`: packages, repositories and their keys, kernel modules, the desktop, and the Ansible bootstrap. ansible-pull owns everything else: `/etc`, `/var`, `/usr/local`, and home directories. The [architecture](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/architecture.md) describes the layers, the file system, the testing strategy, and decisions D1 to D9.

The work lived in an overlay so the traditional hosts kept running the root roles untouched. [`immutable/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable) mirrored the future repository root. [`immutable/ansible.cfg`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/ansible.cfg) searched the overlay's roles before the root's, so a role was copied into the overlay only when it changed. [`immutable/AGENTS.md`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/AGENTS.md) held the overlay's rules, and [`immutable/x1carbon18.yml`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/x1carbon18.yml) was the laptop's playbook.

### The image

[`images/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images) built `workstation-kde` from `quay.io/fedora/fedora-kinoite:44`, pinned by digest. [`Containerfile.kde`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/Containerfile.kde) copied and ran one [script](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/scripts) per step, then ran `bootc container lint --fatal-warnings`:

- `opt.sh`: makes `/opt` a real directory in the image, replacing Kinoite's link to `/var/opt` (decision D9), so packages installed there update with the image.
- `ansible.sh`: `ansible-core` and the `ansible.posix` and `community.general` collections, from Fedora's packages.
- `base.sh`: tools every host needs, at whatever version Fedora packages: Emacs, `wget`, 7-Zip, `fd`, `bat`, `ripgrep`, `fzf`, `gcc`, `inotify-tools`, `plocate`, Tailscale, btrbk, and btrfsmaintenance, with their `/var` directories moved to `tmpfiles.d`.
- `updates.sh`: enables `bootc-fetch-apply-updates.timer` with a drop-in that stages updates without applying them.
- `virtualization.sh` and `virt-viewer.sh`: libvirt, QEMU, OVMF, swtpm, `virt-install`, the Python bindings, and `xorriso`. The first generates a `tmpfiles.d` file from the 30 directories the packages create under `/var`.
- `onepassword.sh`, `google-chrome.sh`, and `zoom.sh`: each vendor's package, with its signing key checked into [`keys/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/keys) and verified by fingerprint. 1Password's setgid helpers get groups with fixed IDs, 450 to 452, declared to sysusers.
- `remove-firefox.sh`: removes Kinoite's Firefox for Mozilla's Flatpak.
- `fonts.sh`: Cascadia Mono, Roboto, and Lato, fonts that web pages name without serving.

Images were pushed by hand to the public GHCR package `ghcr.io/seantwie03/workstation-kde`, tagged with their date and commit and promoted to `:stable`, the tag every host tracked, only after passing imgman's tests. The [images README](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/README.md) covers building, the signing keys and their rotation, and publishing.

### Kickstarts and the x1carbon18 install

[One kickstart per host](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/kickstart) installed both the hardware and its VM. `%pre` read `imgman.*` kernel arguments pointing at the test registry, the VM's disk, and a throwaway LUKS passphrase; without them, as on hardware, it used the published image and the real system disk, and Anaconda asked for the passphrase.

- `ostreecontainer` installed the image, and `ignoredisk --only-use` limited Anaconda to the system disk, so a data disk, such as desktop22's games SSD, survives.
- btrfs subvolumes for `/`, `/var`, and `/var/home`, with nested subvolumes for `~/.cache`, `~/.local/share/containers`, and `~/Downloads`, so snapshots of home leave them out.
- LUKS2 on laptops, enrolled after install for TPM2 + PIN, `systemd-cryptenroll --tpm2-device=auto --tpm2-with-pin=yes --tpm2-pcrs=7`, with a recovery key in 1Password (decision D8).
- `%post` undid three things Anaconda does that break a bootc host: the `/` line in `/etc/fstab`, which fails `systemd-remount-fs`; a `default.target` link to `multi-user.target`; and KDE's first-boot wizard, which `/etc/plasma-setup-done` skips.

The [install runbook](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/x1carbon18-install.md) records the hardware install, and [`docs/devices/x1carbon18/x1carbon18.md`](devices/x1carbon18/x1carbon18.md) the hardware survey before it.

### imgman

[imgman](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/imgman) built the images and tested them in VMs that stood in for hosts: about 2,500 lines of standard-library Python, with 1,700 lines of tests, run through uv. Its [README](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/imgman/README.md) documents it, and [`imgman-plan.md`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/imgman-plan.md) holds its design, including commands never built: `test upgrade`, `image promote`, and `system prune`.

```text
imgman image build   [FLAVOR] [--all]                  build and lint an image
imgman machine init  [HOST]   [--all] [--flavor NAME]  install a host's VM disk with its kickstart
imgman machine run   [HOST]   [--all] [--flavor NAME] [--no-gui]
                                                       boot a host's VM from a fresh overlay
imgman machine ssh   [HOST]   [COMMAND ...]            run a command as root in the VM, or open a shell
imgman machine gui   [HOST]                            open the VM's display in remote-viewer
imgman machine rm    [HOST]   [--all]                  stop the VM and remove its overlay
imgman test image    [HOST]   [--all] [--flavor NAME] [--rm] [--no-gui]
                                                       install if needed, boot fresh, and check the VM
imgman test playbook [HOST]   [--all] [--flavor NAME] [--rm] [--no-gui]
                                                       run the host's playbook from the working tree, twice
```

How it worked:

- **Installs:** it pushed the image to a local registry on `127.0.0.1:5000`, which VMs reached as `10.0.2.2` through QEMU's user networking, and booted the Fedora netinst ISO's kernel and initrd directly, with the host's kickstart appended to the initrd as a cpio archive, as `virt-install --initrd-inject` does. It watched the installer's console and stopped QEMU on Anaconda's first error. An install took about 7 minutes per host.
- **Staleness:** each disk recorded the image ID, the kickstart's SHA-256, and the pushed digest, and was reinstalled only when one changed.
- **Boots:** every boot used a throwaway copy-on-write overlay, with Secure Boot enforced from OVMF's Secure Boot firmware. Four systemd credentials passed through SMBIOS supplied a one-time root SSH key, the hostname, the LUKS passphrase, and a drop-in that skipped ansible-pull. imgman reached the VM over SSH on a virtual socket.
- **Checks:** `test image` checked a clean boot with no failed units, the digest `bootc status` reported, read-only `/usr` and `/opt`, writable `/etc` and `/var`, the `/srv` and `/usr/local` links, Secure Boot, the kickstart's btrfs layout and a snapshot of home leaving `~/.cache` out, `sean`'s UID, `graphical.target` with the display manager active, LUKS2 where the kickstart encrypts, Google Chrome rendering a page, and `bootc upgrade --check` reaching the registry.
- **Locks:** a per-host lock kept two commands from changing one host's VM at once.

The [`test-bootc-image`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/.agents/skills/test-bootc-image) skill taught coding agents to use imgman.

### Install rules

The overlay's [`AGENTS.md`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/AGENTS.md#image-or-runtime) gave software five places, and asked before anything was added to the image:

1. A pinned release in `/usr/local`, through `pinned_install`, by default.
2. The image, for software that ships only as an RPM, must run from `/opt`, integrates with the OS, or that something in the image needs, and for basic tools that any recent Fedora version serves.
3. A Flatpak, for graphical apps Flathub verifies or that more than 25,000 people install a month.
4. mise, for development tools whose version differs by project.
5. The vendor's own installer, run once, for tools that update themselves.

### The overlay roles

Each role was rewritten for an image-based host and tested in x1carbon18's VM. At the tag, under [`immutable/roles/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles):

- [`pinned_install`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/pinned_install) (new): installs pinned releases into `/usr/local/lib/<tool>/<version>`, verified by checksum, with a `current` link and links for commands, bash completions, desktop entries, icons, man pages, and fonts. It keeps previous versions for rollback and prunes links it no longer manages.
- [`mise`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/mise) (new), with [`nodejs`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/nodejs), [`python`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/python), [`rust`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/rust), and [`dotnet`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/dotnet): per-project tool versions, with defaults for every user pinned in `/etc/mise/conf.d`, replacing fnm, rustup, and per-language installers.
- [`cli`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/apps/cli): Neovim, gh, and other tools as pinned releases shared by every user, the bash dotfiles, Emacs's setup, and a `locate` wrapper that skips snapshots, caches, and container storage.
- [`fonts`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/apps/fonts): cut from about 7.7 GB on desktop25 to Iosevka Curly, Ubuntu Mono, and M+ 1 Code, as pinned releases.
- [`ai`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/apps/ai): Claude Code, Codex, OpenCode 2, and the Antigravity CLI from their vendors' installers, which keep them current, run so they leave the bash dotfiles alone.
- [`gui`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/apps/gui): Kitty as a pinned release, since teaching depends on choosing its upgrades, and Firefox, Inkscape, qBittorrent, Haruna, and Skanpage from Flathub.
- [`flatpak`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/flatpak): Flathub through `community.general`'s modules, and an `install` entry point other roles call.
- [`libvirt`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/libvirt): the `default` and `isos` storage pools, a shared ISO directory, virt-manager from Flathub, and `start-latest-snapshot`.
- [`btrfs`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/btrfs): hourly btrbk snapshots of home by absolute path, readable only by root, and a monthly scrub through a writable mount of each btrfs file system.
- [`ansible_pull`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/ansible_pull), [`core`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/core), [`nextdns`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/nextdns), [`tailscale`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/system/tailscale), [`podman`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/runtimes/podman), and [`onepassword`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles/apps/onepassword): what remained of each once its packages moved into the image.

The [role checklist](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md#role-checklist) records every role's decisions and tests, including the roles of desktop22, desktop25, and odroidh3plus that were never ported.

## Timeline

- **2026-09-26:** planning on the `immutable` branch ([`bootc-spike-2026-planning`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026-planning)).
- **Phases 0 and 1:** the overlay, the first KDE image, and a first VM harness, later replaced by imgman.
- **Phase 2:** imgman and the kickstarts, prototyped by hand on desktop22 first. The first image was published on 2026-11-06.
- **Phase 3:** x1carbon18 installed from its image on 2026-11-27 and 2026-11-28, with TPM2 + PIN enrolled and `:stable` republished.
- **Phase 4:** x1carbon18's roles ported, one at a time, from 2026-11-28 to 2026-12-09.
- **2026-12-09:** the assessment that follows in the appendix.
- **2026-12-10:** the decision to stay on standard Fedora.

## What was learned

### Building images

- **`/var` reaches a host only at install.** bootc copies an image's `/var` once, so anything a package leaves there never reaches an upgraded host, and the lint fails the build. Each package's directories become `tmpfiles.d` entries. For libvirt's 30 directories, the build script listed `/var` before and after installing and generated the entries from the difference, with each directory's owner and mode. Install steps also leave files in `/run`, such as `/run/gluster` and `/run/selinux-policy`, which the lint catches too.
- **`/opt` must be in the image.** Kinoite links `/opt` into `/var`, where packages would never update. Zoom's programs look for their files under `/opt/zoom`, so it could not move to `/usr/local` as a pinned release.
- **Groups need stable IDs when files in the image belong to them.** Groups an image creates get dynamic IDs, which can differ from build to build, so 1Password's setgid helpers needed fixed group IDs declared to sysusers. Groups that own no file in the image, such as `libvirt`, are created at boot by sysusers.
- **Every `dnf` step costs more than its packages.** Each separate step added roughly 80 to 115 MB to its layer beyond the packages it installed, probably dnf rewriting the RPM database. The image was about 4.7 GB compressed and 10.7 GB unpacked.
- **Layer order sets update size.** A host downloads only changed layers, but every step after a changed one is rebuilt. A change to the last step, the fonts, was about 50 MB; a change to `base.sh`, about 1.5 GB.
- **Fedora's release images are not signed,** and publish only the major-version tag, so a build is reproducible only through the base digest it records (decision D2).

### Installing and booting

The Phase 2 prototypes, recorded in the [plan](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md#phase-2-imgman-and-the-x1carbon18-kickstart), established:

- Fedora 44's Anaconda resolves `%include` of a file written in `%pre`, and installs with the `ostreecontainer` and `ignoredisk` commands in it.
- btrfs takes `compress` from the file system's first mount, which on a bootc host is the initramfs mounting root, so it must be in `rootflags` on the kernel command line, not in fstab.
- The image's initramfs finds the encrypted volume from `rd.luks.uuid`, and the TPM2 token in the LUKS2 header, without `/etc/crypttab`, which it never sees.
- An installer booted with `-kernel` skips shim, so it boots with standard firmware; the installed system boots with Secure Boot enforced.
- Kinoite 44 ships Plasma Login Manager, not SDDM.
- `/boot` is 2 GB, with 262 MB per distinct kernel and initramfs. bootc keeps only the booted image and one rollback; `ostree admin pin` keeps more, but pins never expire.
- Staged updates work as designed: a drop-in runs `bootc upgrade` without `--apply`, and the new image boots at the next reboot.

### Placing software

- **Placement decisions changed after investigation.** Zoom moved from a planned pinned release to the image because of `/opt`. Chrome moved from a planned Flatpak to the image, because 1Password's browser integration needs a browser outside a sandbox, and 1Password's own Flathub release supports neither browser integration, the CLI integration, nor the SSH agent. Firefox moved from Kinoite's RPM to Mozilla's Flatpak.
- **Flatpak sandboxes have limits.** virt-manager's Flatpak needs the system connection added by hand and storage pools to reach ISOs, since it cannot browse `/var/lib/libvirt`. Solaar would need device access.
- **KDE notices new icon directories only on reload.** Its apps list a theme's directories when they load it, so `pinned_install` sends sessions the D-Bus signal KDE's settings send when the icon theme changes.
- **Fonts:** fontconfig rescans a directory whose modification time changed, so linking a font's whole version directory makes updates visible without `fc-cache`. A survey of 32 developer websites in headless Chrome found only Liberation and Noto fallbacks in the VM, while desktop25's Google Fonts copy made `monospace` and `sans-serif` resolve to Noto Sans Arabic.
- **Self-updating tools cannot be managed by mise.** Installed by mise, `codex update` and `opencode upgrade` both refused, unable to detect the installation method. Installers that edit shell startup files need `~/.local/bin` on `PATH`, or `--no-modify-path`, to leave the dotfiles alone.
- **Pinning by version is not pinning by content.** ShellCheck publishes no checksums, and its releases are not immutable, so mise could verify only HTTPS. A `mise.lock` would record the checksum, and mise holds back releases newer than 24 hours by default.

### Snapshots

- **btrbk works without mounting the btrfs top level:** absolute paths, with no `volume` section, snapshot `/var/home` into a subvolume at `/var/.btrbk_snapshots`.
- **btrfsmaintenance's default scrub target, `/`, is not btrfs on a bootc host,** and a scrub through the read-only `/sysroot` fails with `EROFS`, so the role scrubs through each file system's first writable mount.
- **libvirt snapshots in virt-manager:** an external snapshot of a running guest saves memory beside the guest's first disk, which was the RHEL DVD in `rhel-lab`'s guests, until `rhel-lab` attached it after the hard disks. Each revert adds an overlay beside every disk with a file, read-only ISOs included. `snapshot='no'` on a read-only disk does not last, since libvirt drops it from the saved definition. Internal snapshots avoid the files but pause the guest and need BIOS guests.

### Testing

The VM tests caught problems before x1carbon18 did:

- `pinned_install` unpacking archives with modes only root could read.
- Packages leaving files in `/var` and `/run`.
- Roles that changed something on every run.

The same VMs let a coding agent iterate on real questions: running `rhel-lab`'s `create_vms.yml` end to end, with a nested VM booting into the installer under nested KVM; testing self-updates; comparing snapshot types; and checking btrbk and the scrub on the real layout. That loop is the spike's most reusable workflow.

## Why the spike ended

An image-based OS makes every change to `/usr` expensive: an image build, a VM test of every host, a download, a reboot of every host, and every app relaunched. Keeping software out of the image avoids that, but each program then needs somewhere else to live, and machinery to install it there. So every program paid one way or the other: deliberation, to keep it out of the image, or waiting, to put it in. The install rules chose which way each program paid; they could not remove the cost. On workstations where new software arrives often, that cost recurred constantly, for benefits that matter most on machines whose software is settled.

The [appendix](#appendix-the-full-assessment) holds the full assessment: the pros and cons, where the friction came from, and the alternatives weighed: a Distrobox for the image's awkward apps, Nix with flakes and devshell, and staying on standard Fedora.

## Ideas never built

These were designed, and some partly researched, but never built or tested. They are where a redo would pick up.

- **NVIDIA through Universal Blue's signed modules.** Decision [D3](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/architecture.md#d3-nvidia-modules-from-universal-blue) proposed that NVIDIA images install Universal Blue's prebuilt open kernel modules and the matching driver packages from `ghcr.io/ublue-os/akmods-nvidia-open`, mounted only for the build step that runs its installer.
  - **Why:** building `akmod-nvidia` in the image takes 10 to 15 minutes, needs `kernel-devel` to match the image's kernel exactly, and needs a private signing key in CI.
  - **Cost:** each NVIDIA host enrolls Universal Blue's public certificate once, kernel updates wait for matching modules, and the open modules support only Turing and newer GPUs, which covers the RTX 4070 SUPER and the RTX 2070.
  - **Unproven:** Phase 6 never started. Open question Q3 asked about the certificate's provenance, how quickly matching modules follow Fedora's kernel updates, and what builds do in between. Phase 6 also planned to study [how Bazzite builds its NVIDIA images](https://universal-blue.discourse.group/t/bazzite-45-is-here/12702) since Fedora 45, in one build stage with the NVIDIA additions behind a build argument.
- **CI publishing and promotion** (decision D5, Phase 7): imgman in a privileged Fedora container on GitHub's Ubuntu runners, with `/dev/kvm` passed through; CI builds weekly and on change, tests each build in every host's VM, and promotes it to `:stable` only after `imgman test upgrade` upgrades a converged VM to it and rolls back.
- **Image signing** (Q17): keyless cosign signatures from GitHub Actions' identity, and hosts enforcing a signature policy with `bootc switch --enforce-container-sigpolicy`. Until then, hosts tracked unsigned images.
- **A server image** (Phase 9): odroidh3plus on fedora-bootc, with `cage` for its retro-gaming kiosk.
- **Desktop switching by image** (Q13): `bootc switch` replaces `/usr` but not the configuration in home, which a switch would still need handled.
- **A coding agent's user** (Phase 18): `smn-dev-bot3246`, UID 1500, sharing checkouts in `/srv/s` with `sean` through a `sourceshare` group.

## What carries forward

[`post-bootc-spike-plan.md`](../post-bootc-spike-plan.md) carries these into standard Fedora.

Role improvements to port to the root roles:

- `pinned_install`, for tools every user shares, verified by checksum, with versions kept for rollback.
- `mise` and the runtime roles, for per-project tool versions.
- `cli`'s pinned tools and its `locate` wrapper.
- The slimmed `fonts` role.
- `ai`'s self-updating installers, run without touching the dotfiles.
- `gui`'s Flatpaks and pinned Kitty, and the `flatpak` role's `install` entry point.
- `libvirt`'s pools and ISO directory, and `virt-install` for `rhel-lab`.
- `btrfs`'s scrub targeting and snapshot permissions.
- The overlay's conventions: `0700` directories in home directories, shell completions, `/usr/local` for shared tools, and home directories for self-updating ones.

Workflow ideas to keep:

- A VM of every host, installed from a kickstart and kept with named snapshots, for testing changes and for agents to iterate in.
- Capability tests run in those VMs, and in CI on GitHub's KVM runners.
- Staged updates: dnf5's offline transactions, staged on a schedule and installed at the next reboot, as bootc staged images.
- An install priority list instead of placement rules: Fedora's repositories, then official releases or verified Flatpaks, then COPRs, then community Flatpaks.

## Redoing the spike

### Where to start

Check out [`bootc-spike-2026`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026) and read, in order:

1. This document's appendix, for why the spike ended.
2. The [architecture](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/architecture.md), for the decisions and what they ruled out.
3. The [plan](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md), for the phases, the role checklist, and the open and answered questions.
4. The [images README](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/README.md) and the [install runbook](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/x1carbon18-install.md).

The kickstarts, the image scripts, and imgman's design are the most reusable pieces. The overlay roles will have been ported to the root by then.

### What to re-check

- **The cost of an image change,** above all: build time, how much a host downloads, and whether updates can apply without closing every app. Look for rechunked images, which split an image into content-based layers so an update downloads only changed packages, as Fedora already does for Kinoite, and for bootc's soft reboots.
- **Publishing:** CI building, testing, promoting, and signing images, ideally before anything else.
- **NVIDIA:** whether Universal Blue's signed modules, or Fedora's own, are reliable enough for desktop22 and desktop25.
- **Flatpak:** whether 1Password, Chrome, Zoom, and virt-manager work fully as Flatpaks, which would empty most of what the image held reluctantly.
- **Alternatives:** Universal Blue's Aurora as a base, a Distrobox for awkward apps, and Nix, whose flakes were still experimental upstream in 2026.

### What made it painful

- Deciding where each program lives, and machinery for each new kind of program.
- The wait for every image change, and a download and reboot on every host.
- Packages written for a writable system: `/var`, `/run`, `/opt`, groups, and polkit.
- Publishing by hand, and ordering every role change after the image it needs.

A redo could start where the cost is lowest: a host whose software rarely changes, such as a server, or the practice laptop alone.

### Questions left open

From the plan's [open questions](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md#open-questions):

- **Q3:** Universal Blue's NVIDIA modules: certificate provenance, how quickly matching modules follow Fedora's kernels, and what builds do in between.
- **Q5:** how long published images are kept.
- **Q12:** odroidh3plus's cutover: downtime for NFS clients, and keeping `/srv` on its own volume.
- **Q13:** switching desktops replaces `/usr` but not the configuration in home.
- **Q17:** image signing and the hosts' signature policy.
- **Q18:** disk encryption for desktop22, desktop25, and odroidh3plus.

## Link index

At [`bootc-spike-2026`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026):

- [`immutable/`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable): the whole overlay.
- [Architecture and decisions](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/architecture.md).
- [Pros and cons](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/pros_cons.md), as written during the spike.
- [Migration plan](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md), [original plan](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/original-plan.md), [validation walkthrough](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/validation.md), and [x1carbon18 install runbook](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/x1carbon18-install.md).
- [Images](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images): the [README](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/README.md), [`Containerfile.kde`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/Containerfile.kde), [scripts](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/scripts), [keys](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/keys), [kickstarts](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/images/kickstart), and [`hosts.toml`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/images/hosts.toml).
- [imgman](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/imgman): its [README](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/imgman/README.md), [source](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/imgman/src/imgman), [tests](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/imgman/tests), and [design](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/imgman-plan.md).
- [Overlay roles](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/immutable/roles), the overlay's [`AGENTS.md`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/AGENTS.md) and [`ansible.cfg`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/ansible.cfg), and [`x1carbon18.yml`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/x1carbon18.yml).
- The [`test-bootc-image`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026/.agents/skills/test-bootc-image) skill.

At [`bootc-spike-2026-planning`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026-planning): the planning history on the `immutable` branch.

## Appendix: the full assessment

Written on 2026-12-09 and 2026-12-10, while x1carbon18 ran its image, as [`immutable/docs/pros_cons.md`](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/docs/pros_cons.md). Copied here unchanged, except for its headings.

An assessment written on 2026-12-09, about a month after the first image was published (2026-11-06). x1carbon18 runs a bootc image and has every role ported except `network_storage`. desktop22, desktop25, and odroidh3plus still run traditional Fedora, and the NVIDIA image, CI publishing, the server image, the restores and cutovers, and the coding agent's user are not started: 96 of the plan's 168 items are open.

### What came before

Traditional Fedora on every host, configured by ansible-pull from this repository. 41 roles install software with 97 package tasks, 10 added DNF repositories, global `npm` installs, and a few downloads. `dnf-automatic` applies every update daily, and Btrfs snapshots with Snapper provide root rollback. Adding a program is usually one `package:` task, sometimes with a repository and its key.

### What replaced it

Each host boots a bootc image built from Kinoite by the scripts in `images/`, and ansible-pull manages only `/etc`, `/var`, `/usr/local`, and home directories. Software goes to one of five places under the install rules in `AGENTS.md`: the image, a pinned release in `/usr/local` through `pinned_install`, a Flatpak, mise, or the vendor's own installer for tools that update themselves. imgman builds each image, installs each host into a VM with its kickstart, and tests the image and the playbook there. Images are pushed to GHCR by hand.

### Pros

- **Whole-OS updates and rollback.** An update is one known, tested build. It downloads and stages in the background and applies only at the next reboot, and the previous build stays one GRUB entry away. Before, `dnf-automatic` changed the running system daily, and Snapper rolled back a file system state rather than a known build.
- **No drift.** `/usr` is read-only, so everything installed is in this repository, in an image script or a role. Removing something from the image removes it from every host, and changing desktops replaces `/usr` without leftover packages.
- **Whole-host testing before the hardware.** imgman installs a host from its own kickstart in a VM, checks Secure Boot, encryption, the file system layout, and a clean boot, then runs the playbook twice. It caught real problems before they reached the laptop: `pinned_install` unpacking archives with modes only root could read, packages leaving files in `/var` and `/run` that a bootc host never receives, a nested VM test that proved `rhel-lab` works, and roles that were not idempotent.
- **A smaller, verified attack surface.** The OS is read-only, every pinned download is checked against a checksum, and vendor signing keys are pinned by fingerprint. Secure Boot and LUKS2 with TPM2 + PIN cover the laptop. Some of this would work on traditional Fedora too.
- **Practice with RHEL 10 image mode.** The workflow is the one RHEL 10 uses, which the course teaches in RH134's chapter on image-based RHEL.
- **A cleanup that was overdue.** The fonts role went from about 7.7 GB on desktop25 to about 650 MB, global `npm` installs are gone, development tools moved to per-project versions in mise, and graphical apps come from Flathub. None of this needs an immutable OS: the runtime roles also work on standard Fedora.

### Cons

- **Every program is a placement decision.** Where before a program was one `package:` task, now each one is weighed against five places and their exceptions, and several decisions changed after investigation:
  - Zoom was to be a pinned download, but its programs only run from `/opt/zoom`, so it went in the image.
  - Google Chrome was to be a Flatpak, but 1Password's browser integration needs it outside a sandbox, so it went in the image.
  - Kitty, one package before, became a pinned release with linked desktop entries, icons, man pages, and generated completions, because teaching depends on choosing its upgrades.
  - Fonts took three rounds, each adding a feature to `pinned_install`.
- **Every image change means waiting, at the desk and on every host.** A package change means:
  1. Building the image, which also runs its lint.
  2. Testing every host's VM. A changed image means reinstalling each host's VM disk, about 7 minutes per host, before the playbook test.
  3. Pushing the image to GHCR by hand.
  4. On each host, downloading the update, unpacking it, rebooting, and relaunching every app.

  The download is only the changed layers, but every build step after a changed one is rebuilt. A change to the last step, the fonts, is about 50 MB. A change to `scripts/base.sh` rebuilds everything after it, about 1.5 GB compressed, and a Fedora base update adds Kinoite's changed layers on top. The first install of the 4.7 GB compressed image unpacks to about 10.7 GB. A role that needs the new package must not reach `main` before the image does, or the next ansible-pull fails.
- **Packages fight the read-only layout.** Anything a package leaves in `/var` or `/run` fails the image lint and must be recreated at boot instead: libvirt's packages create 30 directories, now generated into a `tmpfiles.d` file. Software that runs from `/opt` must be in the image. 1Password's setgid helpers need groups with fixed IDs, declared to sysusers. Fedora's btrfsmaintenance scrubs `/`, which is not btrfs on a bootc host.
- **User-space installs need machinery.** `pinned_install` grew features for each new kind of download: tools with no commands, whole-directory links, single files that are not programs, archives with private modes, and a D-Bus signal so KDE notices new icons without a new login.
- **Sandboxes have rough edges.** virt-manager's Flatpak needs the system connection added by hand and storage pools to reach ISOs, Solaar would need device access, and Firefox's profile has to be copied into the Flatpak's directory.
- **Infrastructure to own.** imgman is about 2,500 lines of Python with 1,700 lines of tests, `pinned_install` about 600 lines of tasks, plus 11 image scripts, the kickstarts, and a 900-line plan. Still to build: CI publishing and signing, NVIDIA modules for two hosts, a server image, home directory restores, three cutovers, and the move of all this to the repository root.
- **Pinned versions need hands.** Every tool in `/usr/local` has its version and checksum pinned in this repository, so each update is a commit, where `dnf-automatic` used to update everything daily.
- **Bigger downloads.** The workstation image is about 10.7 GB, and each separate `dnf` step adds roughly 80 to 115 MB to its layer beyond the packages it installs.

### Where the friction comes from

An image-based OS makes every change to `/usr` expensive: an image build, a VM test of every host, a download, and a reboot of every host. Keeping software out of the image avoids that, but each program then needs somewhere else to live and machinery to install it there. So every new program pays one way or the other:

- **Kept out of the image,** it costs deliberation: which of the other four places fits, whether it runs from there, and what `pinned_install`, a Flatpak sandbox, or mise needs to support it. This is the friction the install rules produce, and they exist to keep image changes rare.
- **Put in the image,** it costs waiting: another image change, with the test time, downloads, and reboots above, and a reason for the image to change again with each of its updates.

The policies choose which way each program pays; they cannot remove the cost. Relaxing them, such as with "Fedora packages it, so it goes in the image" as the default, would trade deliberation for more frequent image changes. Some steps can shrink the waiting without removing it:

- CI that builds and tests images off the workstation.
- Ordering the Containerfile so steps that change often come last.
- Rechunking the image, as Fedora does for Kinoite's own layers, so an update downloads only changed packages.
- bootc's soft reboot, which restarts userspace without the kernel and firmware, though apps still close.

On traditional Fedora, a program costs one `package:` task and no reboot, and updates apply daily in place.

### Options

1. **Continue as designed.** Keep the install rules and finish the plan for all four hosts, accepting the deliberation for each new program.
2. **Continue on bootc with more in the image.** Fedora packages go in the image without deliberation. It trades deliberation for more frequent image changes, each with its test time, downloads, and reboots, partly offset by CI, layer ordering, and rechunking.
3. **Build on Universal Blue's Aurora (KDE) instead of Kinoite.** It already ships codecs, fonts, NVIDIA support, Homebrew, and Distrobox, trading the control and practice that decision D1 wanted for less work. Its own image updates still mean downloads and reboots.
4. **Use bootc only where software rarely changes.** An image suits a host whose software set is settled, such as a server or a kiosk, and the practice laptop. Workstations where new software arrives often stay on traditional Fedora with the improved roles, which support standard Fedora.
5. **Return to traditional Fedora everywhere.** Keep the improvements: mise, Flatpaks, the fonts cleanup, and imgman's VM tests, which could install standard Fedora too.

### Allowing one Distrobox

The proposal: one Distrobox per user, created from Fedora's toolbox image at the image's Fedora version (`registry.fedoraproject.org/fedora-toolbox:44`), holding the graphical apps that are in the image only reluctantly: Google Chrome, 1Password, and Zoom. Each would be installed with `dnf` inside the container and exported to the desktop's launcher.

#### How Distrobox works

These points come from Distrobox's documentation and source:

- **It wraps rootless Podman.** It runs a container that shares the user's home directory, the Wayland and X11 sockets, D-Bus, `/dev` and the udev database, the SSH agent, networking, and removable devices. So graphical apps, audio, webcams, and USB devices work as they would on the host.
- **It is not a sandbox.** Its documentation says isolation "is not the main aim": a containerized app has the same access to the home directory as one in the image, unlike a Flatpak.
- **The GPU works through the container's own drivers.** Intel and AMD GPUs use the container's Mesa drivers, as on the host. NVIDIA needs the `--nvidia` option, which brings the host's NVIDIA driver libraries into the container.
- **Fonts:** the container sees the host's `/usr/share/fonts`, which Distrobox mounts at the container's `/usr/local/share/fonts`, and the fonts in the home directory. It does not see the host's `/usr/local/share/fonts`, where `pinned_install` puts fonts such as Iosevka Curly.
- **Exports are per user.** `distrobox-export --app` copies an app's desktop entry and icons into the user's home directory, with the command rewritten to `distrobox enter` the container. `--bin` writes a wrapper script into a directory the user chooses, such as `~/.local/bin`.
- **Containers are per user, too.** Each user's rootless Podman keeps its own, under `~/.local/share/containers`.
- **A container can be described in a file.** `distrobox assemble` creates one from an INI manifest that names its image, extra packages, setup commands, exported apps, and the NVIDIA option. A manifest kept in this repository would let any host recreate it.
- **Packages update without a reboot.** `dnf upgrade` inside the container, or `distrobox upgrade --all` from the host, updates them in place.
- **Availability:** Fedora packages Distrobox (version 1.8.2.6, about 480 KB installed), but Kinoite does not ship it, so it would be one image addition. Kinoite ships Toolbx, which shares the same integration but has no command for exporting apps.

#### Cons it would remove

- **Image changes for these apps.** Chrome, 1Password, and Zoom updates would no longer rebuild, test, and publish the image, or reboot the hosts. Their layers are about 1 GB of the image's 4.7 GB compressed, about 2.5 GB unpacked, so every host's first download and every rebuild of those layers would shrink by that much.
- **Adapting them to the read-only layout.** A container's `/opt` is writable, so Zoom, Chrome, and 1Password run from it as their packages expect. The image would no longer need 1Password's groups with fixed IDs, their sysusers entries, or its patched polkit policy.
- **Some deliberation.** A graphical app that ships only as an RPM, needs `/opt`, or has no good Flatpak would have a default home where it installs the usual way, with `dnf` and the vendor's repository.

#### Cons it would not remove

- **System services stay in the image.** libvirt and QEMU, btrbk, btrfsmaintenance, Tailscale, and anything else that runs as a system service, loads kernel modules, or needs polkit on the host.
- **Fonts for host apps.** Host apps such as Firefox's Flatpak and Kitty still need theirs from the image or `pinned_install`. The image's web fonts would serve Chrome in the container too, through the shared `/usr/share/fonts`.
- **Upgrades that must be chosen.** Kitty's version would stay pinned, and Zoom has no package repository, so its updates would remain a manual download in the container too.

#### Cons it would add

- **Per-user setup.** Each user needs their own container, exports, and updates. A role could create them from a manifest, but the coding agent's user would need its own if it ever needed these apps.
- **Unpinned state outside the image.** The container's packages update on their own schedule, like the `dnf-automatic` of before. Unless a manifest recreates the container, its contents are per-host state that this repository does not record, which decision D1 rejected for rpm-ostree layering.
- **A second Fedora to keep in step.** A major Fedora upgrade of the image would mean recreating each container on the new toolbox image.
- **Integration gaps for 1Password.** These features are why 1Password is in the image, and they are the least likely to work. 1Password's support staff advise a browser installed from a deb or rpm package for browser integration, and community reports of 1Password in a Distrobox describe the desktop app working while browser integration fails. With Chrome and 1Password in the same container, it might work, but nothing found confirms it. Unlocking with the system password and the CLI integration use polkit: the host's polkit reads policies only from the host's `/usr`, so it would not know 1Password's policy installed in the container, and those features would likely fail. The SSH agent's socket is in the home directory, so host programs could likely still use it.
- **Untested for Zoom.** Audio and webcams come through the shared devices and sockets, and screen sharing on Wayland goes through the desktop portal over the shared D-Bus, so they should work. No source confirms it for a Distrobox.
- **Small frictions.** The first launch after login starts the container, which adds a moment. Exported entries carry an "(on container)" label unless it is turned off. 1Password's autostart entry and the default browser would have to name the exported desktop entries.

So a Distrobox would take Chrome and Zoom out of the image at the cost of per-user, unpinned state. For 1Password it would probably lose the features that put it in the image. That is testable before deciding: in the x1carbon18 VM, a container with Chrome and 1Password would show whether browser integration, unlocking with the system password, and the CLI integration work.

### Using Nix for the image's apps

The proposal: Nix, the package manager, installed beside the image on each bootc host, with a flake in this repository pinning nixpkgs, and Home Manager installing each user's packages from it. It would take over the image's apps where it can, and, with flakes and [devshell](https://flake.parts/options/devshell.html), replace mise for per-project tools, so that one technology installs all user software. This section covers only the apps in the image and mise; replacing Ansible with Nix is a separate question.

#### What the image installs today

- **The Ansible bootstrap:** `ansible-core`, its collections, `git`, and Python.
- **System services:** Tailscale, btrbk, btrfsmaintenance, `plocate` and its timer, and libvirt's daemons.
- **Command-line tools:** `bat`, `fd`, `fzf`, `ripgrep`, 7-Zip, `wget`, `gcc`, `inotify-tools`, Emacs, and Kitty's terminfo.
- **Graphical apps:** Google Chrome, 1Password, Zoom, and `virt-viewer`.
- **Virtualization tools:** `virt-install`, `xorriso`, and the libvirt Python bindings.
- **Fonts:** Cascadia Mono, Roboto, and Lato, for web pages.

#### How Nix would work on these hosts

These points come from the Nix, Home Manager, nixpkgs, and devshell sources:

- **`/nix` must exist on a read-only root.** The Determinate Nix installer has an `ostree` planner for immutable systems. It keeps the store in a writable directory, `/var/home/nix` by default, and bind-mounts it on `/nix` with a `nix.mount` unit. To create `/nix`, it runs `chattr -i /`, which assumes an ostree root that can be made mutable. On these images, `/` is a read-only composefs mount, so the image would add an empty `/nix` directory once, as it already adds `/opt`.
  - The default store location is inside the `home` subvolume, which btrbk snapshots hourly, so the store would need `--persistence` pointing elsewhere, such as `/var/lib/nix`.
  - On SELinux systems, the installer also loads its own policy module.
- **Flakes are still experimental upstream.** Upstream Nix still lists `flakes` as an experimental feature that must be turned on. The Determinate installer installs Determinate Nix by default, which enables flakes, and installs upstream Nix only as an unsupported option.
- **One lock pins everything.** The flake's `flake.lock` pins one nixpkgs revision, and each package's sources are fixed by hash in nixpkgs. So every package is pinned and verified at once, and `nix flake update` moves them all forward in one commit. Switching takes effect without a reboot, and the previous generation stays one command away.
- **Graphical apps need the host's GPU drivers wired in.** Programs from nixpkgs look for OpenGL and Vulkan libraries in `/run/opengl-driver`, which only NixOS provides. On other distributions, Home Manager's `targets.genericLinux.gpu` module builds a directory of drivers from nixpkgs and prints a command to run once with sudo. That command writes a `tmpfiles.d` entry that links the directory at `/run/opengl-driver` at each boot, and Home Manager warns when the drivers need refreshing. The alternative, nixGL, wraps each program instead.
- **Unfree apps are packaged but not cached.** nixpkgs packages Google Chrome, Zoom, and 1Password as unfree, so the flake must allow unfree packages. nixpkgs' binary cache does not carry unfree packages, so each host downloads them from their vendors and patches them locally.
- **devshell replaces mise's per-project tools.** A project's `flake.nix` declares its tools in a devshell; `nix develop`, or direnv on entering the directory, puts them on `PATH`. devshell adds a menu of commands and a clean environment, can read its settings from a TOML file, and its README labels it unstable.

#### Cons it would remove

- **Image changes for user software.** Chrome, Zoom, the command-line tools, the virtualization tools, and `virt-viewer` would leave the image, so their updates would no longer rebuild, test, and publish it, or reboot the hosts. The image would shrink to the OS, its services, the Ansible bootstrap, and what must stay there, as listed below.
- **Most of the deliberation.** A user program would have one home, the flake, instead of five. The image would keep only what Nix cannot provide well.
- **Machinery for single tools.** `pinned_install`'s per-tool versions and checksums, and mise's version pins, would become one flake lock, updated by one command. `pinned_install`'s growing list of special cases would be Nix's: desktop entries, icons, man pages, completions, and fonts are already part of packages.
- **Adapting apps to the read-only layout.** nixpkgs already adapts them: Zoom runs in a `buildFHSEnv` container that provides the `/opt/zoom` it expects, with PipeWire and Wayland libraries.
- **Weak verification.** Every source and vendor binary is pinned by hash in nixpkgs, where mise could only download ShellCheck over HTTPS.

#### Cons it would not remove

- **System services stay in the image:** Tailscale, btrbk, btrfsmaintenance, `plocate`'s timer, libvirt's daemons and the Python bindings `start-latest-snapshot` imports, and the Ansible bootstrap. Running services from Nix on a non-NixOS host is part of the separate question of replacing Ansible.
- **1Password stays in the image.** Its integrations depend on host setup that Nix cannot make on another distribution. NixOS gives it a setgid `1Password-BrowserSupport` wrapper in group `onepassword`, a polkit policy, and `/etc/1password/custom_allowed_browsers`. The Nix store holds no setgid files, and the host's polkit reads only its own policy files, so 1Password from Nix would lose browser integration, unlocking with the system password, and the CLI integration, as in a Flatpak or a Distrobox.
- **Fonts for Flatpak apps stay in the image.** Firefox's Flatpak reads the host's fonts but cannot see `/nix`, so a link to a font in the Nix store would be broken inside its sandbox. The web fonts would stay in `/usr/share/fonts`.
- **Upgrades that must be chosen still need a choice.** A pinned nixpkgs pins Kitty too, but `nix flake update` moves every package at once. Holding Kitty back while the rest updates means a second nixpkgs input or an overlay.

#### Cons it would add

- **A second complex technology beside Ansible.** It includes the Nix language, flakes, Home Manager, and overlays, and flakes remain experimental upstream. The Distrobox option adds a tool; this one adds a way of working.
- **Setup on every host:**
  - an empty `/nix` in the image;
  - the store's location outside `home`;
  - the installer's SELinux module, which is per-host state in `/etc/selinux` unless the image ships it;
  - Home Manager for each user, and its one-time GPU setup with sudo.

  Desktop entries and icons from Home Manager reach the launcher only through the session's `XDG_DATA_DIRS`, which Home Manager's generic Linux target manages.
- **GPU drivers from nixpkgs.** Nix's graphical apps use Mesa from nixpkgs, not the image's. That works for Intel and AMD GPUs, but NVIDIA's userspace libraries must match the host's kernel module version exactly. On desktop22 and desktop25, whose modules come from Universal Blue (decision D3), each driver update on either side could break GPU acceleration in Nix's apps until the other catches up.
- **A second copy of the system's libraries.** Nix packages bring their own glibc, Mesa, Qt, and the rest, beside Fedora's in the image. The store grows with each generation kept and needs garbage collection.
- **Updates wait for nixpkgs.** Chrome and Zoom update when nixpkgs' maintainers update them and the flake's lock moves, rather than from their vendors' repositories. nixpkgs' master had Chrome 159.0.8154.58 on 2026-12-10.

#### devshell in place of mise

- **Pro: one lock for every project's tools.** A project's tools come from its own `flake.lock`, verified by hash, from the binary cache, with no `mise trust` step: a project's flake is code you choose to run with `nix develop` or `direnv allow`.
- **Pro: native dependencies come with the tools.** A devshell can provide system libraries and compilers that mise cannot, such as a project's C libraries, without adding them to the image.
- **Con: versions are what a nixpkgs revision has.** nixpkgs has one patch release per major version at each revision: on 2026-12-10, `nodejs_24` was 24.22.3, beside `nodejs_22`, `nodejs_26`, and `nodejs_27`, and .NET had `dotnet-sdk_6` to `dotnet-sdk_11`. An exact pin that the revision lacks means another nixpkgs input at an older revision, or a third-party overlay such as rust-overlay or fenix, which can read `rust-toolchain.toml`. mise installs any released version, and reads `.nvmrc`, `.node-version`, and `rust-toolchain.toml` directly.
- **Con: every project needs a flake.** Projects outside this repository, such as `rhel-lab` and the course's slide decks, would each need a `flake.nix` and `flake.lock`, or would keep using their own version files. Collaborators without Nix still need another way to get the tools.
- **Con: devshell is labeled unstable.** Plain `mkShell` from nixpkgs is the stable alternative, without devshell's command menu and clean environment.

So Nix would remove most image changes for user software and replace `pinned_install` and mise with one lock, at the cost of a new technology to learn, per-host setup, and GPU handling outside NixOS. It would not move system services, 1Password's integrations, or the fonts Flatpaks need. It is testable before deciding: in the x1carbon18 VM, Determinate Nix with a bind-mounted `/nix`, Home Manager, and Chrome and Zoom from nixpkgs would show the GPU setup, launcher integration, and SELinux in practice.

### Staying on traditional Fedora

The proposal: stop the migration and keep every host on standard Fedora, with ansible-pull and the existing roles, installing software from a priority list:

1. Fedora's repositories.
2. A pinned release (pinned_install role) from the official source, or a verified Flatpak.
3. A community COPR.
4. A community Flatpak.

#### Cons

- **Switching desktops is messy without a reinstall.** Desktops install side by side as packages, and trying one is quick: on Fedora 44, Noctalia is `dnf install noctalia` from Fedora's updates repository, beside `niri` and Quickshell. Leaving it is the mess. Removing its packages leaves their dependencies, configuration, and session entries behind, and two desktops installed together can compete over portal backends, polkit agents, notification daemons, and autostarted services. This repository's `wm` roles for Hyprland, niri, Waybar, dunst, and fuzzel record earlier hops. On bootc, by contrast, a desktop is a separate image that `bootc switch` replaces cleanly, and switching back is the same. But decision D2 builds niri on fedora-bootc, so trying Noctalia there would first mean composing and maintaining a whole niri image in this repository.
- **Recovering from a bad update is hard under time pressure.** Twice last semester the workstation failed shortly before a class, and both times rolling forward felt safer than an unpracticed Snapper rollback.
  - **NVIDIA:** `dnf-automatic`, set here to `apply_updates = yes`, updates the running system weekly. When it replaced the NVIDIA driver, akmods built the new kernel module for the new kernel, while the old kernel kept running the old module against the new user-space libraries. The mismatch lasts until a reboot.
  - **Font cache:** the second failure was a bad font cache.
  - **Rollback:** Snapper restores a file system state, not a known build, and only someone who has practiced it can use it calmly in 20 minutes.
  - **On bootc:** updates stage in the background and apply only at a reboot, so the running system never changes underneath you. The previous build is one GRUB entry away. Only partly for fonts: the cache for the image's own fonts is built into the image and tested with it, but fonts that Ansible installs in `/usr/local/share/fonts` are outside the image and cached on each host, as on standard Fedora.
- **Less experience with bootc.** RHEL 10's image mode, which RH134 teaches, is the direction Red Hat is taking. Staying on standard Fedora gives no practice with it.
- **Drift.** Packages installed by hand, or left behind when a role stops installing them, stay until someone removes them.
- **Updates land untested.** Every host takes each week's updates directly from Fedora and the third-party repositories. An image is built, linted, and tested in a VM before any host boots it.
- **COPRs extend trust and can replace Fedora's packages.** A COPR is built from its maintainer's own spec, with no Fedora review, and it can ship newer versions of packages Fedora also has. On desktop25, the Hyprland COPR offers `quickshell` 0.3.2 beside Fedora's 0.2.1, so `dnf upgrade` takes the COPR's.

#### Pros

- **Installing software takes no deliberation.** One priority list answers every case, and most programs come from the first entry. A package installs into the running system in seconds, from Fedora or a vendor's repository, with no image build and no reboot. Packages that expect `/opt`, setgid helper groups, or system polkit policies, such as Zoom and 1Password, install as their vendors intend, with every integration working.
- **No image pipeline.** There are no image builds, no VM reinstalls of every host, no pushes to GHCR, no 1.5 GB downloads per host, and no reboots to apply a change. Nothing needs CI publishing or signing (Phase 7), an NVIDIA module workflow (Phase 6), a server image (Phase 9), or cutovers with home directory restores (Phases 10 to 15). Those phases hold most of the plan's 96 open items.
- **Boring, well-trodden tools.** dnf, RPM Fusion's NVIDIA akmods, and `dnf system-upgrade` are what most Fedora users run, and the existing 41 roles already work.
- **This project's improvements carry over.** The runtime roles support standard Fedora: mise for per-project tools, Flatpaks from Flathub, the slimmed `fonts` role, `pinned_install`, and the `ai` role. imgman's VM tests could install standard Fedora too, which Phase 19 plans.

#### Mitigations for the cons

- **Offline updates instead of live ones.** dnf5 can store an upgrade with `dnf5 upgrade --offline` and apply it during the next boot with `dnf5 offline reboot`, as KDE Discover does. `dnf5-automatic` has no offline mode, but with `apply_updates = no` it still downloads updates in advance. That keeps the running system from changing underneath you and avoids the NVIDIA mismatch, without giving up dnf.
- **Older kernels as a quick rollback.** Fedora keeps the last three kernels in GRUB by default, so a kernel or kernel-module regression needs only a reboot into the previous kernel. User-space regressions still need Snapper or a roll forward.
- **Rollback drills.** Practicing a Snapper rollback in a VM, or on a spare evening, would make it an option before class.
- **Trying desktops away from the workstation.** A VM, or a second user account, would let you try Noctalia without leaving its packages on the workstation, and a reinstall every few desktop hops would clear what accumulates.
- **bootc practice on one host.** x1carbon18 can stay on its image for RHEL image-mode practice while the other hosts stay on standard Fedora.


### Workflow improvements worth keeping

Whatever happens to the hosts' OS, imgman brought two workflows this project did not have before.

#### A VM for every host

`hosts.toml` lists the hosts imgman can stand in for, each with its own kickstart, data disks, memory, and CPUs: desktop22, desktop25, and x1carbon18 today, and odroidh3plus once its server image exists (Phase 9).

- **How it works.** `imgman machine init` installs a host's VM disk with the host's own kickstart. `machine run` boots it from a fresh overlay, so every change made in the VM is discarded when it stops. `machine ssh` runs commands in it as root, and `test playbook` copies the working tree in and runs the host's playbook twice, expecting nothing to change on the second run.
- **Why it suits an AI agent.** An agent can change a role, apply it to a disposable copy of the host, read what failed, and try again, without touching the hardware. Starting over costs one reboot. This project used that loop to:
  - find that `pinned_install` unpacked archives with modes only root could read;
  - run `rhel-lab`'s `create_vms.yml` end to end, with a nested VM booting into the installer;
  - show that Codex and OpenCode cannot update themselves when mise installed them;
  - compare internal and external libvirt snapshots;
  - check btrbk's snapshots and the scrub on the real file system layout;
  - compare how 32 websites render fonts.

  A task such as "stand up GitLab on odroidh3plus from its Omnibus container image" fits the same loop: write the role, apply it to odroidh3plus's VM, check GitLab answers, and repeat. GitLab's container needs several GB of memory, so its VM would get more than the 6 GB default in `hosts.toml`.
- **Limits.** A VM tests the OS and its configuration, not the hardware. NVIDIA modules, TPM2 unlocking, audio, Wi-Fi, suspend, and external displays need the real machine. The VM also lacks the NFS shares and real data, unless the test provides stand-ins, as the games SSD's data disk does.

#### Capability tests in CI

An image makes the whole OS an artifact that CI can test before any host gets it. Phase 7 plans this on GitHub's Ubuntu runners:
- **Where it runs:** imgman, inside a privileged Fedora container with `/dev/kvm` passed through.
- **Image changes:** CI builds each image, installs it into each host's VM, runs the playbook and the capability tests, and promotes the image only when they pass.
- **Playbook changes:** CI tests them against the current image without building anything.
- **Upgrades:** `imgman test upgrade` would upgrade a converged VM to the new build, then roll it back, testing both directions.

What makes the results trustworthy is that a host boots the very image CI tested, identified by its digest.

#### Keeping them on standard Fedora

Phase 19 already plans to point imgman at standard Fedora. A kickstart with `%packages` in place of `ostreecontainer` installs a package-based system from the same netinst ISO, with the same user, and `test playbook` runs unchanged. Both workflows carry over, with differences:

- **A VM matches the host less exactly.** With no image, a VM installed today gets today's packages, while the host holds whatever accumulated since its install. Tests show that current Fedora plus the playbook converges, not that the host's exact system does.
- **Installs cost more, once.** A package-based install downloads every package from Fedora's mirrors. imgman already keeps each host's installed disk and boots overlays on it, so that cost is paid again only when the kickstart changes, and a `dnf upgrade` in the overlay brings it current before a test.
- **CI tests playbooks, not an OS.** The same KVM runners can install a VM from the kickstart, or restore a cached disk, then run the playbook and the capability tests for each change. Nothing is published or promoted, because there is no image.
- **Updates can be rehearsed.** With offline updates on the hosts, a week's updates can run first in the VM: `dnf upgrade` on an overlay, then the capability tests, then `dnf5 offline reboot` on the host. It approximates an image's tested build: the VM and the host take nearly the same packages, at nearly the same time, and nothing changes on the host until the reboot you choose.
