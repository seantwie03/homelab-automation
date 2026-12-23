# Immutable migration plan

Move every host from traditional Fedora to bootc images built from this
repository, keeping ansible-pull for everything outside the image.

**Current phase:** 4, runtime roles for x1carbon18, with Phase 18 alongside.

This directory holds material that only matters during the migration and is
deleted when it ends. Everything else under `immutable/` is the future
repository root. See [how the overlay works](#how-the-overlay-works).

The original single-document plan is kept as
[original-plan.md](original-plan.md) for its code sketches. The sketches are
unvalidated starting points for the real files. Delete it once nothing in it is
needed.

## Goal

- Transactional OS updates and rollback, replacing Btrfs/Snapper root rollback.
- Desktop changes by switching images, without leftover packages.
- Hands-on practice with the image-mode workflow used by RHEL 10.
- Everyday CLI tools available directly, without Toolbx, Distrobox, or
  Homebrew.

The reasons and rejected alternatives are in the
[architecture decisions](../docs/architecture.md#decisions).

## Scope

| Order | Host         | Purpose      | GPU             | Target image             | Disk        |
|       |              |              |                 |                          | encryption  |
|-------|--------------|--------------|-----------------|--------------------------|-------------|
| 1     | x1carbon18   | Laptop, the  | Intel UHD 620   | `workstation-kde`        | LUKS2, TPM2 |
|       |              | first bootc  |                 |                          | + PIN       |
|       |              | host         |                 |                          | ([D8][d8])  |
| 2     | desktop22    | Workstation  | NVIDIA RTX 4070 | `workstation-kde-nvidia` | Q18         |
|       |              |              | SUPER           |                          |             |
| 3     | desktop25    | Workstation  | NVIDIA RTX      | `workstation-kde-nvidia` | Q18         |
|       |              |              | 2070, installed |                          |             |
|       |              |              | before cutover  |                          |             |
| 4     | odroidh3plus | Server,      | Intel           | `server`                 | Q18         |
|       |              | NFS/SMB,     |                 |                          |             |
|       |              | retro-gaming |                 |                          |             |
|       |              | kiosk        |                 |                          |             |

[d8]: ../docs/architecture.md#d8-full-disk-encryption

x1carbon18 goes first. It needs no NVIDIA modules, and it is not the daily driver, so desktop22 carries the daily work while it settles in. It runs Secure Boot with Fedora's signed boot chain, so it needs no signing keys of this repository's own. Its current Fedora install answers the hardware questions before the install wipes the disk. Its home directory holds nothing that is not also on the NFS shares or GitHub, so it is not backed up, and the install starts it empty; desktop22's cutover is the first real run of the restore that Phase 10 rehearses.

Phase 18 replaces section 7 of the original plan, agent workspaces, with a user for a coding agent, without section 7's session mobility (Q19). A self-hosted forge with CI and a container registry, such as Forgejo or GitLab on odroidh3plus, is a separate project; nothing in this plan depends on one.

## How the overlay works

`immutable/` is laid out like the future repository root. It lives on `main`
next to the current tree, and traditional hosts never read it.

1. Add a file under `immutable/` only when it is new or replaces a root file.
   Unchanged files stay at the root.
2. Copy a root file in only when you start changing it. A copy stops receiving
   changes made to the root version.
3. Bootc hosts run `immutable/<host>.yml` with
   `ANSIBLE_CONFIG=immutable/ansible.cfg`. Its `roles_path` lists the overlay
   roles first and the root roles second, so a copied role replaces the root
   one only for bootc hosts. Relative paths in that file resolve from
   `immutable/`.
4. `migration/` never moves to the root.

Exceptions to the mirror rule:

- `immutable/AGENTS.md` holds only the rules that differ from the root
  `AGENTS.md`. Agents load it in addition to the root file. It is merged into
  the root file at the end.
- CI workflows live in the root `.github/workflows/`, because GitHub reads
  workflows only from there.
- Agent skills live in the root `.agents/skills/`, because Codex discovers
  skills only under the directory it starts in (Q11).

## Phases

A phase is done when its "done when" holds, its capability tests pass, and
the durable docs for what it delivered exist under `immutable/`.

A phase that adds a significant capability adds
[capability tests](../docs/architecture.md#capability-tests).

### Phase 0: Overlay setup

**Depends on:** nothing.

**Done when:** `immutable/` is on `main`, `ansible-lint` passes, and ansible-pull
runs on the current hosts are unaffected.

- [x] Copy `immutable/` to `main`.
- [x] Add to the root `AGENTS.md`: "Files under `immutable/` also follow
  `immutable/AGENTS.md`."
- [x] Create `immutable/ansible.cfg`: overlay role directories first, then the
  same directories under `../roles/`.

### Phase 1: First image and VM test loop

**Depends on:** Phase 0, Q1, Q2, Q10, Q11.

**Done when:** a KDE image without NVIDIA builds from `immutable/images/`, its
scripts pass ShellCheck, and it boots in a VM where these checks pass: `/usr` is
read-only, `/etc` is writable, data in `/var` survives an upgrade and a
rollback, and `bootc status` reports the expected image.
`immutable/images/README.md` explains how to build and boot it, and
`immutable/AGENTS.md` lists the build and test commands.

- [x] `immutable/images/Containerfile.kde` and shared scripts: Ansible
  bootstrap (`git`, `python3`, `ansible-core`, collections) and
  `/srv`.
- [x] VM harness: build a disk from the image, boot it with a
  copy-on-write overlay, run the checks over SSH, exit nonzero when a check
  fails.
- [x] Upgrade and rollback rehearsal in the VM.
- [x] Agent skill that wraps the harness.

### Phase 2: imgman and the x1carbon18 kickstart

**Depends on:** Phase 1, Q4.

**Done when:** `imgman test image x1carbon18` passes on a VM disk that Anaconda
installed with x1carbon18's kickstart, encrypted with LUKS2, unlocked
unattended, and booted with Secure Boot enforced; `imgman test image` also
passes for desktop22 and desktop25; `vm_test.py`, `vm_test_tests.py`, and
`vm-test.sh` are deleted; and `immutable/imgman/README.md`,
`immutable/images/README.md`, `immutable/AGENTS.md`, and the
`test-bootc-image` skill describe `imgman`.

- [x] Finish the design in [imgman-plan.md](imgman-plan.md), working through
  a review of it, deleted once every item was resolved.
- [x] Prototype the install by hand on desktop22, with
  `localhost/workstation-kde` and a throwaway kickstart, before writing
  `imgman`. Confirm each assumption the design depends on, and revisit the
  design for any that fails. Its scripts were removed once `imgman` replaced
  them.
  - [x] Fedora 44's Anaconda (44.30) resolves `%include` of a file written in
    `%pre`, and installs with the `ostreecontainer` and `ignoredisk` commands
    it contains. The data disk stayed blank.
  - [x] The netinst ISO's kernel and initrd boot under QEMU with `-kernel` and
    `-initrd` and read a kickstart appended to the initrd as a cpio archive.
    Stage 2 is `inst.stage2=hd:LABEL=Fedora-E-dvd-x86_64-44`, the ISO's
    volume ID.
  - [x] Anaconda pulls from the test registry at `10.0.2.2:5000` after `%pre`
    marks it insecure. `bootc status` reports the pushed digest, and
    `bootc upgrade --check` reaches the tag once the installed VM marks the
    registry insecure too.
  - [x] With `ostreecontainer`, Anaconda's `user --uid=1000` creates `sean`
    with its home directory before `%post` runs, and a `%post` creates the nested `~/.cache`
    subvolume inside `home`. After `restorecon`, it is labeled
    `cache_home_t`, and a file in it is absent from a snapshot of `home`.
  - [x] A fresh install reaches `running` with no failed units, but only
    after three `%post` fixes, now in "Kickstart Targets" in
    [imgman-plan.md](imgman-plan.md): Anaconda's `/` line in `/etc/fstab`
    fails `systemd-remount-fs`, its `default.target` override selects
    `multi-user.target`, and without `/etc/plasma-setup-done` KDE's
    first-boot wizard takes the seat.
  - [x] With `-display none` and no SPICE server, the VM reaches
    `graphical.target` with the display manager active. Kinoite 44 ships
    Plasma Login Manager, not SDDM, so checks use `display-manager.service`.
  - [x] `-no-reboot` makes QEMU exit 0 when the kickstart's `reboot` runs,
    and the disk then boots without `-kernel`, from a fresh copy of
    `OVMF_VARS.fd`, in about 18 seconds.
  - [x] Fedora 44's systemd (259) applies a
    `systemd.unit-dropin.ansible-pull.service` credential passed through
    SMBIOS: the service is condition-skipped with `Result=success`, and the
    system stays `running`.
  - [x] Kinoite ships `rsync` and `spice-vdagent`, and `remote-viewer`
    connects over `spice+unix://` and shows the login screen. In the KDE
    Wayland session, pasting host text into the guest works, but copying out
    of the guest does not: `spice-vdagent` sees the clipboard only through
    XWayland. Resizing the viewer window resizes the guest display.
  - [x] The install takes about 6.5 minutes (377 and 389 seconds), compared
    with about 5 minutes for `bcvk to-disk`.
- [x] A kickstart per workstation host, `immutable/images/kickstart/<host>.ks`, for desktop22, desktop25, and x1carbon18:
  - `ignoredisk --only-use` limits the installer to the system disk, so
    desktop22's games SSD survives. In the VM, a blank disk from the host's
    `data_disks` in `hosts.toml` stands in for it.
  - A btrfs `home` subvolume at `/var/home`, with nested subvolumes for
    directories that home snapshots exclude: `~/.cache`,
    `~/.local/share/containers`, and `~/Downloads`.
  - Fixed UIDs, so restored files keep their owners.
  - `en_US.UTF-8`, a `us` keyboard, and `America/Chicago` on every host.
  - `sean` gets a bootstrap password: a yescrypt hash published in the
    kickstart, changed at first login. A locked account has no way in on the
    first boot, because workstations run no SSH server (Q15).
  - btrfs compression actually applies. btrfs takes `compress` from the
    filesystem's first mount, which on a bootc host is the initramfs
    mounting root from `rootflags=subvol=root`, so Anaconda's
    `compress=zstd:1` in fstab never took effect. The prototype confirmed it
    with `filefrag`: no compressed extents until a second
    `rootflags=subvol=root,compress=zstd:1` was on the kernel command line.
    The initramfs combines both `rootflags=`: compression applied with the
    appended one after Anaconda's (added with `rpm-ostree kargs`) and before
    it (written by each kickstart's `bootloader --append`).
  - The same file installs the hardware and the VM. Only the image URL, the
    system disk, and the plain-HTTP registry differ: `%pre` reads the
    `imgman.url`, `imgman.disk`, and `imgman.insecure-registry` kernel
    arguments, each falling back on its own to the hardware value, checks
    that the system disk exists, and writes the image and disk to a file the
    kickstart includes.
- [x] `immutable/images/hosts.toml`, with `flavor` and, for desktop22,
  `data_disks`. Every workstation maps to `kde` until Phase 6 adds
  `kde-nvidia`.
- [x] Prototype encryption and Secure Boot by hand, extending the prototype's
  scripts, before `imgman` relies on them.
  Every assumption held, with `x1carbon18.ks` itself:
  - [x] With `ostreecontainer`, Anaconda creates a LUKS2 container (aes-xts,
    argon2id) holding the btrfs volume from a `part btrfs.01 --fstype=btrfs
    --grow --encrypted --luks-version=luks2 --passphrase=...` line that
    `%pre` writes to `/tmp/target.ks`. The EFI partition and `/boot` stay
    unencrypted, and the install takes 407 seconds, against 392 without
    encryption.
  - [x] Without `--passphrase`, Anaconda stops before touching any disk and
    asks: "Please provide a default LUKS passphrase for all devices you want
    to encrypt."
  - [x] The installed VM unlocks unattended from a `cryptsetup.passphrase`
    systemd credential passed through SMBIOS: the initramfs receives it, and
    `systemd-cryptsetup` unlocks the volume without a prompt. No `swtpm` is
    needed. The initramfs finds the volume from the `rd.luks.uuid` kernel
    argument Anaconda adds, not from the `/etc/crypttab` it also writes,
    which the image's initramfs never sees.
  - [x] The installed VM boots with Secure Boot enforced, from
    `OVMF_CODE.secboot.fd` and a fresh copy of `OVMF_VARS.secboot.fd`, with
    `-machine q35,smm=on` and `-global driver=cfi.pflash01,property=secure,value=on`,
    and `mokutil --sb-state` reports `SecureBoot enabled`. The installer boots
    with the standard firmware: firmware verifying a kernel passed with
    `-kernel` accepts only Microsoft's keys, and Fedora's kernel is signed by
    Fedora, which only shim trusts.
  - [x] `rd.luks.options=discard` on the kernel command line, set with
    `bootloader --append`, lets TRIM reach the disk: `dmsetup table` shows
    `allow_discards`.
- [x] `immutable/images/kickstart/x1carbon18.ks`, from desktop25's, with the `part` line `%pre` writes: the VM gets the throwaway passphrase `imgman` passes as `imgman.luks-passphrase`, and the hardware gets no `--passphrase`, so Anaconda asks for one.
- [x] `imgman` as a standard-library-only uv project in `immutable/imgman/`,
  installed with `uv tool install --editable` (see "Project Layout" in
  [imgman-plan.md](imgman-plan.md)) and following its "Non-Functional
  Requirements & Code Style": ruff, pyrefly's strict preset, and pytest in a
  pinned `dev` group. Phase 2 needs `image build`, `machine init`, `run`,
  `gui`, `ssh`, and `rm`, and `test image`; `system prune` follows in
  Phase 5, and `test playbook` in Phase 3. `machine init` installs with
  Anaconda from a Fedora netinst ISO that you download, verify, and place in
  `imgman`'s cache; a missing ISO fails the prerequisite check with download
  and placement instructions. `machine init` boots the ISO's kernel and initrd
  directly with the kickstart injected into the initrd, as
  `virt-install --initrd-inject` does. Build it in steps, each passing the
  four checks in `immutable/imgman/README.md`:
  - [x] Skeleton: `pyproject.toml` and `uv.lock`, the argument parser with
    usage errors exiting 1, `hosts.toml` parsing, exit codes, prerequisite
    checks, the per-host lock, and their tests. Every command parses and
    exits 3 with "not implemented yet".
  - [x] `image build`.
  - [x] `machine init`, porting the prototype's `install.sh`.
    `imgman machine init x1carbon18` installs an encrypted disk in 7 minutes,
    and the disk boots with Secure Boot enforced, unlocks from the credential,
    and runs the digest its `.inputs` file records. Also done:
    - It waits until the registry answers on `/v2/` before pushing.
    - It creates `~/.cache/homelab-images` with `chattr +C`, but only when the
      directory does not exist yet; an existing cache keeps copy-on-write
      until `system prune --all --disks` empties it.
    - It finds the installer ISO from the Containerfile's
      `FEDORA_MAJOR_VERSION` before running anything, and explains how to get
      a missing one.
    - It passes `imgman.luks-passphrase` with the other `imgman.*` arguments.
    - It writes the kickstart into the initrd itself, as a cpio archive, so
      `cpio` is not a prerequisite.
    - `%pre` echoes its errors to `/dev/console`, so they reach `console.log`.
    - It detects a failed install by watching `console.log` for Anaconda's
      error output (`ScriptError`, "An error occurred", a Python traceback)
      and stops QEMU at once, with a 30-minute timeout as the backstop.
      Anaconda's `%onerror` did not run after a `%pre` failure, so the
      kickstarts have none.
    - It takes the host's lock, and refuses while the host's VM is running.
  - [x] `machine run`, `ssh`, `gui`, and `rm`, porting the prototype's
    `boot.sh` and `vm.sh`, with the Secure Boot firmware and the
    `cryptsetup.passphrase` credential. `machine run x1carbon18` boots and
    answers over SSH in 13 seconds; `machine ssh` reports a failed command
    with exit 3; `machine gui` refuses a VM started with `--no-gui`.
    `machine run` installs a missing disk while holding the host's lock,
    because a second `flock` on the same file from the same process would
    find the host busy.
  - [x] `test image`, which also checks that Secure Boot is enabled and, for a
    kickstart that encrypts, that the root filesystem is on a LUKS2 device.
    `imgman test image x1carbon18` passes all 15 checks in 20 seconds when
    the disk is current. The data-disk check moved into `machine init`: by
    the time `test image` boots, the VM's data disks are new blank overlays,
    so the installer checks the disks the install itself saw with
    `qemu-img map`. `imgman test image --all` passes for desktop22,
    desktop25, and x1carbon18, installing the two missing disks, in 14 minutes.
- [x] Port `vm_test.py`'s layout checks to `imgman`, then delete
  `vm_test.py`, `vm_test_tests.py`, `vm-test.sh`, and `immutable/images/`'s
  `ruff.toml` and `ty.toml`, whose settings moved to
  `immutable/imgman/pyproject.toml`. `test image` runs the layout checks;
  `imgman`'s own tests replace `vm_test_tests.py`. Its synthetic upgrade and
  rollback are not ported; `test upgrade` replaces them in Phase 7. Its
  `ansible-pull --version` and collection checks are not ported either: they
  restate the image's package install, and converging the playbook in the VM
  exercises both.
- [x] Capability test: a file that `sean` writes under `~/.cache` is absent
  from a snapshot of the `home` subvolume. It is one of `test image`'s checks.
- [x] Durable docs for `imgman`, with the existing docs pointing at them:
  - `immutable/imgman/README.md`: installing and using `imgman`, its
    commands and checks, exit codes, prerequisites, the installer ISO, how it
    works, and "Changing imgman", replacing the "Testing in a VM" and
    "Changing the test harness" sections of `immutable/images/README.md`.
  - `immutable/images/README.md`: the file table lists `hosts.toml` and
    `kickstart/`; "Changing an image" uses `imgman image build` and
    `imgman test image`; a "Hosts and kickstarts" section covers the
    kickstarts; the `COLLECTIONS` step is gone.
  - `immutable/AGENTS.md`: after changing anything under `immutable/imgman/`,
    follow "Changing imgman", replacing the `vm_test.py` rule.
  - `test-bootc-image` skill: its commands and description use `imgman`.
    Phase 7 adds `imgman test upgrade` to it.
  - [imgman-plan.md](imgman-plan.md) moved here from `immutable/images/`
    instead of being deleted: it still holds the design for the commands
    later phases add (`test playbook`, `test upgrade`, `image promote`,
    `system prune`) and the code style. Delete it once they exist and
    `immutable/imgman/README.md` covers them.

### Phase 3: x1carbon18 install

**Depends on:** Phase 2.

**Done when:** x1carbon18 boots its image from GHCR with Secure Boot on and its disk unlocked by TPM2 + PIN, `immutable/x1carbon18.yml` converges through the ansible-pull timer, a `bootc upgrade` to a newer build and a `bootc rollback` keep `/var/home`, and the install runbook in `migration/` matches what was done.

- [x] Survey the hardware from x1carbon18's current Fedora install, recorded in `docs/devices/x1carbon18/x1carbon18.md`. The system disk is `/dev/disk/by-id/nvme-LENSE30512GMSP34MEAT3TA_1207865800766`, Secure Boot was off, and the TPM is version 2, so TPM2 + PIN works (D8). Phase 4's audio and laptop checks were not run on Fedora, where the laptop has worked for years. Two findings change Phase 4's checks: the fingerprint reader, a Synaptics `06cb:009a`, has no libfprint driver, so its check is dropped; and Fedora's VA-API driver decodes MPEG-2, JPEG, VP8, and VP9 but not H.264, HEVC, or VC-1, which on Fedora came from RPM Fusion. fwupd installed the latest dbx, but its BIOS (1.59 to 1.68) and Intel ME updates failed: the firmware updater returns straight to the boot menu. Neither is needed for the install. Retry them on the bootc install, where fwupd starts its updater through shim, or use Lenovo's bootable BIOS ISO; either way, re-enroll the TPM afterwards.
- [x] No home directory backup: x1carbon18's home directory holds nothing that is not also on the NFS shares or GitHub, so the install starts it empty.
- [x] Publish by hand: push `localhost/workstation-kde` to the public GHCR
  package `ghcr.io/seantwie03/workstation-kde`, tagged with its date and git
  commit (D5), and move `:stable`, the tag x1carbon18 tracks, to it only after
  `imgman test image x1carbon18` passes. CI publishing and signing follow in
  Phase 7 (Q17); until then the laptop tracks unsigned builds pushed by hand.
  Podman logs in with the `gh` CLI's token, after
  `gh auth refresh --scopes write:packages`, with
  `gh auth token | podman login ghcr.io --username seantwie03 --password-stdin`.
  The first push was `:20261106-7ad2330` and `:stable`, both
  `sha256:3d9059c1…`, the digest the x1carbon18 VM had passed `test image`
  with. The package was made public on github.com, and anonymous pulls work.
  To publish a build: check that its image ID is in
  `~/.cache/homelab-images/x1carbon18/passed/`, then push it under its
  date-and-commit tag and under `:stable`.
- [x] Capability test: a VM installed from the test registry
  `bootc switch`es to `ghcr.io/seantwie03/workstation-kde:stable`, boots it,
  and `bootc upgrade --check` reaches GHCR without credentials.
- [x] OS updates (Q6): updates download and stage in the background, and apply only at the next reboot you do. Nothing reboots the laptop on its own. `images/scripts/updates.sh` enables `bootc-fetch-apply-updates.timer`, which every image ships disabled, with a drop-in that runs `bootc upgrade` without `--apply`. Tested in the x1carbon18 VM: after a newer build was pushed, the service staged it without rebooting, and the next reboot booted it, with the previous build kept for rollback.
  - Kept deployments, decided 2026-12-08: the default stays, the booted image and one rollback, so GRUB lists two. bootc and ostree have no setting for how many to keep; `ostree admin pin <index>` keeps a deployment through upgrades and in GRUB, and bootc 1.17 reports it as `pinned: true` (checked in the VM). A pin never expires, and `/boot` is 2 GB, with 262 MB per distinct kernel and initramfs (243 MB of it initramfs), so keeping more automatically needs a cap, such as a service after each boot that pins the booted deployment and unpins all but the 5 newest pins. Images built on the same pinned Kinoite digest share one kernel's files. Pin by hand meanwhile: `sudo ostree admin pin booted` after a boot worth keeping.
- [x] `ansible_pull`: the unit runs `immutable/x1carbon18.yml` with the overlay config, and `h` is baked into the image as `immutable/images/bin/h`, so role changes never rebuild the image (D5). The overlay role writes `/etc/ansible-pull.conf`, which the unit loads with `EnvironmentFile=` and `h` reads, so the image holds no host-specific paths. It drops the pip installs, the Snapper hooks, and its `dnf`, `nextdns`, and `podman` dependencies; `nextdns` and `podman` return as Phase 4 ports them. The overlay `core` keeps only the `is_graphical_system` fact; its packages come from the image, with `images/scripts/base.sh` adding the three Kinoite lacks. Fedora 44 packages `wget` and `p7zip` as `wget2-wget` and `7zip`, the names `base.sh` uses. Changed 2026-11-29: `h` moved back into the `ansible_pull` role, which templates it, and `/etc/ansible-pull.conf` is gone; see the role checklist.
- [x] `immutable/x1carbon18.yml`, starting with `ansible_pull`; it gains the
  roles Phase 4 ports.
- [x] `imgman test playbook`: copy the working tree into the VM, then run the
  host's playbook twice, as the `ansible_pull` unit runs it, expecting no
  changes on the second run. `imgman test playbook x1carbon18` converges in
  6 seconds (9 changes) and reruns with no changes; the whole command takes
  12 seconds on a running VM.
- [x] Add the Fedora package of each collection a ported role needs to `immutable/images/scripts/ansible.sh`, which starts with only `ansible.posix`. x1carbon18's roles used only `ansible.posix.sysctl`, in `tailscale`, until 2026-12-05, when `community.general` joined it for the `flatpak` role's modules, and for roles still to port: `gaming` and `retrogaming` install Flatpaks, `smb` or `network_storage` use `sefcontext`, and `ansible_pull` uses `git_config`. Later phases follow the same rule, "To add an Ansible collection" in `immutable/images/README.md`, as they port roles.
- [x] Set the image URL in x1carbon18's `%pre` to
  `ghcr.io/seantwie03/workstation-kde:stable`. VM installs override it with
  `imgman.url`.
- [x] Replace the placeholder system disk in x1carbon18's `%pre` with the `/dev/disk/by-id/` path the survey recorded. Booting the installer with x1carbon18's kickstart now wipes that disk.
- [x] Bootstrap rehearsal: in a fresh x1carbon18 VM with no checkout, the
  `ansible_pull` README's first-run command cloned the repository from
  GitHub and ran `immutable/x1carbon18.yml` with the overlay configuration,
  and `h test` then reran it with no changes.
- [x] Republish `:stable` from current `main`. On 2026-11-28, `:stable` and `:20261128-40a62cc` point to `sha256:79194d4c…`, built on Kinoite 44.20261128.0 with the base pinned by digest, after `imgman test image --all` passed. x1carbon18 upgraded to it.
- [x] An install runbook, [x1carbon18-install.md](x1carbon18-install.md), drafted from the VM rehearsals. Its hardware steps ran on 2026-11-27 and 2026-11-28, and the runbook records what the hardware added: approving the Thunderbolt dock from the installer's debug shell, enrolling it with `bolt`, `tailscale up --accept-routes`, and changing the bootstrap password before the first graphical login, so the KDE wallet gets the final password. Its steps:
  - BIOS supervisor password, and Secure Boot on. If the install USB does not
    boot, enable "Allow Microsoft 3rd Party UEFI CA" in the BIOS.
  - Boot the install USB with the kickstart, wired through the docking
    station's Ethernet port, and enter the LUKS passphrase when Anaconda asks.
  - Log in with the bootstrap password and change it.
  - Enroll the TPM: `systemd-cryptenroll --tpm2-device=auto
    --tpm2-with-pin=yes --tpm2-pcrs=7`, then add a recovery key with
    `systemd-cryptenroll --recovery-key` and store it in 1Password.
  - Re-enroll after anything that changes PCR 7, such as a Secure Boot
    database update or toggling Secure Boot, unlocking once with the recovery
    key.
- [x] Confirm on the hardware that the image's initramfs finds the TPM2 token in the LUKS2 header without `/etc/crypttab`. The initramfs is built into the image, so nothing in the host's `/etc` reaches it; if it does not, add `rd.luks.options=tpm2-device=auto` with `bootc`'s kernel arguments. Confirmed on 2026-11-28: after enrollment, the boot asked for the PIN with no kernel argument added.
- [x] Capability test on the hardware: `mokutil --sb-state` reports Secure Boot enabled, and boot asks for the PIN, not the passphrase. Passed on 2026-11-28.
- [x] Upgrade and rollback on the hardware. On 2026-11-28, x1carbon18 upgraded from `:20261126-0574fd6` to `:20261128-40a62cc`, then `bootc rollback` booted the previous build and a second rollback returned to the new one. `/var/home` was intact after each switch. The previous build had its own layout back, with `/opt` linked to `/var/opt` and no Chrome, and its tmpfiles recreated `/var/opt/1Password`, which was removed again after returning.

### Phase 4: Runtime roles for x1carbon18

**Depends on:** Phase 3.

**Done when:** `immutable/x1carbon18.yml` has the roles of the root `x1carbon18.yml`, converges in a VM installed with x1carbon18's kickstart, a second run reports no changes, every role under [x1carbon18](#x1carbon18) is checked off with its README and MONITORING current, the checks below pass on the hardware, and x1carbon18 has been in regular use for a soak period (length to be decided) without falling back.

- [ ] Refactor x1carbon18's roles (see the [role checklist](#role-checklist)), one at a time, testing each with `imgman test playbook` before it reaches the laptop through ansible-pull. A role that needs nothing new from the image can reach `main` at any time. A role that needs new image packages waits until a `:stable` that has them is published, or x1carbon18's next `ansible-pull` fails; batch image changes, because each one is another upload to GHCR.
- [ ] Capability tests, run as `sean` in the VM after the playbook converges.
  For example: opening a TypeScript file in Neovim attaches `ts_ls`, a login
  shell starts without errors, rootless Podman runs a container, and names
  resolve through NextDNS. The `cli` role installs Neovim's language servers
  during convergence, so the test does not race Mason's background install.

Recurring checks move into the MONITORING file of the role or image that owns
them, where `check-homelab-host` uses them after every upgrade:

- [ ] CLI (`cli`): opening a file in a TypeScript project in Neovim attaches
  `ts_ls`, and a login shell starts without errors.
- [ ] DNS (`nextdns`): resolver active, NextDNS DNS-over-TLS works, short names
  resolve through the search domain.
- [ ] NFS (`network_storage`): at home, `/srv/tier1` and `/srv/tier2` automount with the intended permissions.
- [ ] VPN (`tailscale`): authenticates and routes.
- [ ] Audio (image): PipeWire and WirePlumber run; output switching, the microphone, and media keys work.
- [ ] Zoom (image): launches; audio, microphone, webcam, and screen sharing work.
- [ ] Laptop (image): Wi-Fi connects; suspend and resume work; power profiles switch from Plasma's power applet; external displays work over Thunderbolt and HDMI; `vainfo` lists hardware decoding of MPEG-2, VP8, and VP9, the codecs Fedora's driver supports; `fwupdmgr get-updates` runs.

### Phase 5: Runtime roles for desktop22

**Depends on:** Phase 4.

**Done when:** `immutable/desktop22.yml` converges in a VM installed with
desktop22's kickstart, a second run reports no changes, and every role under
[desktop22](#desktop22) is checked off with its README and MONITORING current.

- [ ] Refactor the roles desktop22 adds to x1carbon18's.
- [ ] `immutable/desktop22.yml`.
- [x] Add `imgman`'s host requirements (see "Prerequisites" in `immutable/imgman/README.md`) to the workstation image, so `imgman` runs on desktop22 after its cutover. Done 2026-12-08 with the `libvirt` port, for every image, since the user runs imgman on every host: `scripts/virtualization.sh` brings QEMU, OVMF, and `xorriso`, and graphical images add `virt-viewer`. Fedora's udev rules already give every user `/dev/kvm` and `/dev/vhost-vsock`. `uv` comes from the `python` role.
- [ ] `imgman system prune`, including the old builds and unpinned base images an update day leaves behind; see `system prune` in `imgman-plan.md`.

### Phase 6: NVIDIA

**Depends on:** Phase 2, Q3.

**Done when:** the NVIDIA variant builds, desktop22 has the module-signing
certificate enrolled, and `immutable/images/README.md` covers NVIDIA builds,
enrollment, and certificate rotation. Module loading under Secure Boot can only
be confirmed on hardware, in Phase 12.

- [ ] Before building the NVIDIA option, study how Bazzite builds its NVIDIA
  images since Fedora 45: everything in one build stage, with the NVIDIA
  additions behind a build argument. See the
  [Bazzite 45 announcement](https://universal-blue.discourse.group/t/bazzite-45-is-here/12702)
  and `build_files/` in [ublue-os/bazzite](https://github.com/ublue-os/bazzite).
  `imgman` maps each flavor to its own `Containerfile.<flavor>`, so adopting a
  build argument also means deciding how a flavor selects it.
- [ ] NVIDIA build option using Universal Blue's prebuilt modules.
- [ ] desktop22 and desktop25 map to `kde-nvidia` in `hosts.toml`.
- [ ] Certificate fingerprint checked against a source independent of the
  download.
- [ ] Certificate enrolled on desktop22. Enrollment is stored in firmware, so it
  can happen long before cutover.
- [ ] Capability test: the image's NVIDIA kernel modules are signed by the
  certificate desktop22 enrolled. Loading them is confirmed on hardware in
  Phase 12.

### Phase 7: Image publishing and promotion

**Depends on:** Phase 3, Q5, Q17.

**Done when:** CI builds every image and pushes it to GHCR on change and
weekly, CI tests playbook changes without building an image, published images
are promoted only after `imgman test upgrade` passes, and
`immutable/images/README.md` documents the tag, digest, and retention scheme.

- [ ] `.github/workflows/build-images.yml` at the root, triggered by changes
  under `immutable/images/`, weekly, and manually.
- [ ] Run `imgman` in CI inside a privileged `fedora:44` container on
  GitHub's Ubuntu runners, with `/dev/kvm` and `/dev/vhost-vsock` passed
  through. The container installs the same Fedora packages as desktop22, so
  `imgman`'s Fedora paths and tools hold. Prove it with a throwaway workflow
  first: KVM access, free disk space, QEMU and Podman inside the container,
  caching the installer ISO, and run time.
- [ ] A playbook workflow for changes outside `immutable/images/`: run
  `imgman test playbook` on `:stable`, run the capability tests, and publish
  nothing.
- [ ] Tag, digest, and retention scheme.
- [ ] The GHCR packages are public, so installers pull them without
  credentials.
- [ ] Signing (Q17): CI signs each published image without a long-lived key,
  and hosts enforce a signature policy for `ghcr.io/seantwie03`.
- [ ] `imgman test upgrade`, run before promotion and in CI (see the
  [testing strategy](../docs/architecture.md#testing-strategy)):
  1. Start from a cached disk installed from the current image and converged
     once. Run the working tree's playbook twice, expecting no changes on the
     second run, and run the capability tests.
  2. Upgrade to the new build and reboot. Run the playbook twice and the
     capability tests.
  3. Roll back, reboot, and run the capability tests.

  The cached disks are rebuilt only when the current image changes, so a run
  costs three boots and incremental playbook runs. `test image` has no
  upgrade test of its own: upgrading a build to itself plus a marker file
  only re-tested bootc.
- [ ] `imgman image promote` marks a build as the current image, refusing
  builds that have not passed `test image` and, once a current image exists,
  `test upgrade`. The current image is the oldest published image a host
  runs. Builds carry their git commit in the
  `org.opencontainers.image.revision` label.
- [ ] Capability test: a VM installed from a published image upgrades from
  GHCR to a newer published build and rolls back.

### Phase 8: Runtime roles for desktop25

**Depends on:** Phase 5.

**Done when:** `immutable/desktop25.yml` converges in a VM installed with its
kickstart, a second run reports no changes, and every role under
[desktop25](#desktop25) is checked off with its README and MONITORING current.

- [ ] `immutable/desktop25.yml`.
- [ ] Capability tests in the VM for anything desktop25 adds.
- [ ] Optional: a Niri variant to exercise desktop switching (Q13), with a
  capability test that switching desktops gives a working session.

### Phase 9: Server image and roles for odroidh3plus

**Depends on:** Phase 2, Q12.

**Done when:** the `server` image builds, `immutable/odroidh3plus.yml`
converges in a VM installed with odroidh3plus's kickstart, a second run reports
no changes, and every role under [odroidh3plus](#odroidh3plus) is checked off
with its README and MONITORING current.

- [ ] `server` image: fedora-bootc, no desktop, `cage` for the kiosk.
- [ ] `/usr/local` is the same on both images: a shared script links it to
  `/var/usrlocal` where the base image ships a directory, as fedora-bootc does,
  and adds a tmpfiles rule for `/var/usrlocal/bin`. Neither base image's
  tmpfiles rules create it, although the x1carbon18 VM has it. `bootc
  container lint --fatal-warnings` accepts a fedora-bootc image with the link
  (checked 2026-11-07); booting one waits for odroidh3plus's kickstart.
- [ ] `immutable/images/kickstart/odroidh3plus.ks`, with `ignoredisk
  --only-use` keeping the `/srv` volume, and odroidh3plus in `hosts.toml`.
- [ ] Refactor the server roles.
- [ ] `immutable/odroidh3plus.yml`.
- [ ] Capability tests in the VM: an NFS client mounts each export and reads
  and writes with the intended permissions, an SMB client reads and writes the
  share, karakeep answers over HTTPS, and the kiosk session starts.

### Phase 10: Install rehearsals

**Depends on:** Phases 7, 8, and 9, Q18.

**Done when:** each remaining host's kickstart installs its published image in a
VM with the intended disk layout, a `/var/home` restored from a backup is
readable with correct ownership and SELinux labels, the playbook converges, and
the host's capability tests pass. `immutable/README.md` has the install steps
in "Getting Started".

- [ ] Each kickstart's hardware target installs the host's published image.
  Replace the placeholder image URL and system disk in each kickstart's
  `%pre` with the published image and the disk's `/dev/disk/by-id/` path,
  read on the host with `ls -l /dev/disk/by-id/`.
- [ ] Rehearse each install in a VM, including a restore of `/var/home` from a
  backup. An extra disk stands in for each data disk the install must leave
  alone.
- [ ] A cutover runbook per host in `migration/`, written from its rehearsal.
  Identify disks on the day; device names in the original plan are
  historical.
- [ ] "Getting Started" install steps in `immutable/README.md`, from the
  runbooks, including x1carbon18's.

### Phase 11: desktop22 cutover

**Depends on:** Phase 10, a verified backup.

**Done when:** desktop22 boots its published NVIDIA image, runtime Ansible has
converged, restored data is readable, and the games SSD is intact.

- [ ] Back up, install with the kickstart, restore, and run ansible-pull,
  following the runbook.

### Phase 12: desktop22 acceptance

**Depends on:** Phase 11.

**Done when:** the checks below pass, an upgrade and a rollback on the hardware
keep user and games data, and desktop22 has been the daily driver for a soak
period (length to be decided) without falling back. Checks x1carbon18 already
passed in Phase 4 run again here only through `check-homelab-host`.

- [ ] Gaming (`gaming`): Steam sees the `/srv/games` library; Proton games and
  controllers work.
- [ ] GPU (image): modules load under Secure Boot; `nvidia-smi` reports the
  GPU; CUDA and multi-monitor Wayland work.

One-time checks:

- [ ] `/var/home/sean` restored with correct ownership and SELinux labels.
- [ ] Games SSD mounted at `/srv/games` with its contents intact, and Steam's
  library folder re-added at the new path.

### Phase 13: OS updates

**Depends on:** Phase 12, Q6.

**Done when:** every bootc host tracks `:stable` and receives OS updates as Q6
decides.

- [ ] Automatic OS updates on each host.
- [ ] Capability test: a VM tracking `:stable` installs a newly published
  build on its next update.

### Phase 14: desktop25 cutover

**Depends on:** Phase 13, a verified backup.

**Done when:** desktop25 runs a promoted image and passes the recurring checks
that apply to it.

- [ ] Install the RTX 2070 in desktop25 and enroll Universal Blue's certificate
  there before its cutover.
- [ ] Back up, install with the kickstart, restore, and run ansible-pull,
  following the runbook.

### Phase 15: odroidh3plus cutover

**Depends on:** Phase 13, Q12, a verified backup.

**Done when:** odroidh3plus runs the `server` image; NFS, SMB, karakeep,
orbit, the retro-gaming kiosk, the Tailscale exit node, and `/srv` snapshots
work; and clients' NFS automounts recover.

- [ ] Retire the `/source` export, or move it under `/srv` as an archive. No bootc host mounts it (Q19).
- [ ] Install with the kickstart, keeping the `/srv` volume, and run
  ansible-pull, following the runbook, including downtime for NFS clients.
- [ ] Capability tests on the hardware for what the VM could not cover, such
  as the kiosk on the real display and the Tailscale exit node.

### Phase 16: Move to the root

**Depends on:** Phases 14 and 15.

**Done when:** the repository root is the new tree, `immutable/` is gone, and
every host's ansible-pull run is green.

- [ ] For each copied file, port root changes made since the copy.
- [ ] Delete root files that were replaced or are obsolete, including the `dnf`
  and `rpm_fusion` roles. Decide whether to keep roles no host uses (`niri`,
  `hyprland`, `waybar`, `virtualbox`, and others).
- [ ] Merge `immutable/AGENTS.md` and `immutable/ansible.cfg` into their root
  versions, and remove the pointer line from the root `AGENTS.md`.
- [ ] Move the rest of `immutable/`, except `migration/`, to the root. Update
  CI and skill paths and the ansible-pull unit template.
- [ ] Leave `immutable/<host>.yml` shims that import the root playbooks, and
  `immutable/ansible.cfg`, until every host has run once from the root. Each
  host's unit points into `immutable/` until its next run re-templates it.
- [ ] Delete `immutable/`. Optionally keep a short retrospective in
  `docs/projects/`.
- [ ] Drop imgman's `flatpak_apps` override from `playbook_command` in `immutable/imgman/src/imgman/playbook.py` once image changes have slowed, so playbook tests install the real Flatpaks. Measured on 2026-12-05, Haruna and its KDE runtime, about 425 MB, installed in 22 s, so all of `gui`'s apps should add roughly 1.5 to 2 minutes to the first run in a fresh VM, and about a second to later runs.

### Phase 17: Single `site.yml` (optional)

**Depends on:** Phase 16.

**Done when:** every host runs `site.yml`, the per-host playbooks are gone, and
every host's ansible-pull run is green.

Replaces the near-duplicate per-host playbooks with one playbook. Record the
decision in `docs/architecture.md` first.

- [ ] Each image writes its flavor to `/etc/ansible/facts.d/desktop.fact`, so
  `ansible_local.desktop.flavor` names the booted image.
- [ ] `site.yml` includes the desktop roles (`wm/kde`, `wm/niri`) for that
  flavor, and `host_vars/` holds per-host differences.
- [ ] An inventory that names each host, replacing `--limit localhost`, and an
  ansible-pull unit that runs `site.yml` with it.
- [ ] `imgman test playbook` runs `site.yml` with the same inventory and limit
  as the unit.

### Phase 18: Coding agent user

**Depends on:** Phase 3. Nothing depends on it, so it runs alongside Phase 4, on x1carbon18 first.

**Done when:** `immutable/x1carbon18.yml` creates `smn-dev-bot3246` and the shared checkouts, converges in a VM installed with x1carbon18's kickstart, a second run reports no changes, the capability tests below pass in the VM, and the README of the new `coding_agent` role describes the design. It replaces section 7 of the original plan.

A coding agent runs in autonomous mode as its own user, `smn-dev-bot3246`. The threat model is a confused agent, not a malicious one, so the user limits what a mistake can reach: the agent cannot use `sudo`, read or write `sean`'s home, write the NFS shares, or push to GitHub. Its mistakes reach only the checkouts it shares with `sean`, which git and btrbk snapshots recover.

Rejected: a container per project, as in Canonical's Workshop, which also requires Ubuntu's LXD 6.8. Each container needs its own toolchain, login, and access configuration, where a host user gets them from shared installs and file permissions. Also rejected: separate clones for the agent, exchanged through GitHub branches; both users work in the same checkouts. Accepted: hooks and `.git/config` settings, such as `core.fsmonitor`, that the agent writes run as whoever runs git next, root included in `/var/lib/homelab-automation`.

- [ ] The user `smn-dev-bot3246`, with UID and GID 1500 on every host, fixed as `sean`'s are and clear of the IDs `useradd` hands out from 1000 up. It is in no group that grants more: not `wheel`, `docker`, `libvirt`, or `networkshare`. Its GitHub account is `smn-dev-bot3246` and its Gmail address `smn.dev.bot3246`; its commits use the GitHub account's noreply address. Other agents follow the same pattern, `smn-<purpose>-bot3246`. `bot` in the name discloses that an agent did the work when the account acts on its own; work `sean` reviews and stands behind goes out from his own account. GitHub's terms allow one free machine account per person, as best remembered, so check them before creating a second; GitHub Apps, which act as `<name>[bot]`, are the alternative.
- [ ] The `sourceshare` group, GID 5568, with `sean` and `smn-dev-bot3246`.
- [ ] `/srv/s`, the shared checkouts: a btrfs subvolume at `/var/srv/s`, owned by `sean:sourceshare` with mode `2775`, and a default ACL that gives `sourceshare` `rwX`, so new files stay writable by both users whatever their creator's umask. Add it to btrbk's subvolumes when Phase 4 ports `btrfs`; until then, only git protects its work. The image has `btrfs-progs` and `acl` but only the `ansible.posix` collection, so create the subvolume with `btrfs subvolume create` rather than `community.general.btrfs_subvolume`, and set the ACLs with `ansible.posix.acl`.
- [ ] `/var/lib/homelab-automation` in group `sourceshare` instead of `wheel`, with setgid directories and the same default ACL. Its owner stays `root`, so root's git runs in `ansible-pull` and `h` pass git's ownership check. The `ansible_pull` role's "wheel group can edit" task already resets the checkout to `root:wheel` and `u=rwX,g=rwX,o=rX` on every run, with `changed_when: false`, so change that task's group, rather than adding a second task that the two roles silently fight over. Its `/etc/gitconfig` block, with the marker `ansible_pull`, already marks the checkout as a `safe.directory`; a `coding_agent` block needs its own marker.
- [ ] `/etc/gitconfig` marks the shared checkouts as `safe.directory` and sets `core.sharedRepository=group` for them: git refuses to run in a repository another user owns, and it sets some file modes itself. Check whether git matches `/srv/s` or `/var/srv/s` on a bootc host.
- [ ] A sudoers rule that lets `sean` run commands as `smn-dev-bot3246` without a password, for `sudo -u smn-dev-bot3246 -i`. `sudo` starts no login session, so for rootless Podman or `systemctl --user` the agent needs `machinectl shell smn-dev-bot3246@` instead.
- [ ] No credentials: no GitHub token or SSH key, so the agent commits and `sean` pushes. It logs in to Claude Code and Codex as itself, once per host.
- [ ] Tools (D4): pinned tools are in `/usr/local` for every user, and tools that update themselves, such as Claude Code and Codex, install into each user's home.
- [ ] mise for the agent: not configured yet (deferred 2026-12-05). The runtimes moved to mise in Phase 4 for `sean` only (Q8); nothing has run `mise install` as the agent.
  - Already in place for every user: the versions in `/etc/mise/conf.d/`, the shims on `PATH` through `/etc/profile.d/mise.sh` and `/usr/local/lib/environment.d/60-mise.conf`, `DOTNET_ROOT`, and the completion loaders. The agent's own installs are what is missing: mise puts them in its home, in `~/.local/share/mise`, with rustup in `~/.cargo` and `~/.rustup`.
  - The agent's role depends on `nodejs`, `python`, `rust`, and `dotnet`, so their `conf.d` files exist first, and includes the `mise` role's `tasks_from: install` with `mise_user: smn-dev-bot3246` on every run, so a version a runtime role pins reaches the agent in the same run. Its home directory must exist first, mode `0700`.
  - Check which `node`, `uv`, `cargo`, and `dotnet` the agent's commands find. Claude Code and Codex run commands in non-interactive shells, and `/etc/profile.d` reaches only login shells; Claude Code starts its shell from the user's login profile, but confirm that each tool resolves to a shim there.
  - Decide whether the agent may run `mise install` in a project whose version files name versions that are not installed. Automatic installs are off, so mise waits for that command; rustup's proxies, which interactive shells put first, install a `rust-toolchain.toml` toolchain on their own.
  - Capability test in the VM: as the agent, `node`, `uv`, `cargo`, and `dotnet` run at the pinned versions, and a project's `.nvmrc` selects its version after `mise install` in the project.
- [ ] Capability tests in the VM:
  - Each user edits, commits, and deletes files the other created, in a checkout under `/srv/s` and in `/var/lib/homelab-automation`, and runs git in a checkout the other cloned. Include files that tools such as `pnpm` and `git` created: a tool's own `chmod` rewrites the ACL mask and can drop group write.
  - After the agent has written to `/var/lib/homelab-automation`, the playbook still converges as the `ansible_pull` unit runs it.
  - As `smn-dev-bot3246`, reading `/home/sean` and running `sudo` fail. Once Phase 4 ports `network_storage`, writing `/srv/tier1` fails too.

### Phase 19: Testing roles on standard Fedora

**Depends on:** nothing, so it can run alongside any phase. Its value grows as Phase 4 and later phases port roles.

**Done when:** a command installs a standard, package-based Fedora VM from a kickstart, runs a host's playbook in it from the working tree twice, as `imgman test playbook` does, and the second run changes nothing; every role that supports standard Fedora converges there; and every role that does not says so in its README, as "Standard Fedora" in `immutable/AGENTS.md` asks.

Roles support standard Fedora only by reading so far: `imgman` installs bootc images and nothing else, so nothing tests a role on a package-based install. The `/home` and `/var/home` prune paths in the `cli` role's `updatedb` wrapper are the first case where the two differ.

- [ ] Decide between extending `imgman` and a separate tool. `imgman` already installs a VM from the Fedora netinst ISO with a kickstart, boots it with Secure Boot in QEMU, syncs the working tree over SSH, and runs the playbook twice; a standard Fedora install differs mainly in the kickstart, with `%packages` in place of `ostreecontainer`. A flavor in `hosts.toml` that names a kickstart instead of an image may be enough. Record the decision in `docs/architecture.md`.
- [ ] A kickstart for a standard Fedora KDE Plasma install with the same user, UID 1000, as the bootc kickstarts, and home directories under a real `/home`.
- [ ] The packages that the roles' READMEs list as image requirements. Runtime roles never install them, so the kickstart's `%packages` installs them, or a first run without them checks that every README names what its role needs. An `is_atomic_system` fact in `core`, from `/run/ostree-booted`, would let roles install their Fedora-packaged requirements on standard Fedora themselves; skipped on 2026-12-01 until this phase can test that branch.
- [ ] Run each bootc host's playbook, starting with `immutable/x1carbon18.yml`. Fix differences that are convenient to support, as with `/home` and `/var/home`, and document the rest in each role's README.

## Role checklist

Each entry records what moves to the image and what stays in the runtime role. The entries come from the original plan's audit; confirm each one while refactoring the role. Entries that send software "to the image" predate the install rules in "Image or runtime" in `immutable/AGENTS.md` (2026-11-28, revised 2026-12-01), so check each such entry against them when porting its role.

### x1carbon18

The roles of the root `x1carbon18.yml`, including roles pulled in as dependencies. desktop22 and desktop25 run all of them too.

- [x] `core`: base packages to the image; limits, sysctl, and group membership stay. Checked 2026-11-26: the image has every package the root role installs, and the root role manages no limits, sysctl, or groups. Confirmed 2026-11-28: the overlay `core` keeps only the `is_graphical_system` fact. Of the root role's packages, the image lacks only `p7zip`, replaced by `7zip`, and `python3-dnf` and `dnf-plugins-core`, which only the `dnf` module needs. Its microcode handler rebuilt the initramfs, which the image builds.
- [x] `ansible_pull`: `ansible-core`, `git`, and collections to the image; units, logrotate, and `h` stay; drop pip upgrades, `dnf-makecache` ordering, and Snapper hooks. Move `h` from `immutable/images/bin/` back into the role, installed as `/usr/local/bin/h` with its completion in `/etc/bash_completion.d/`, then remove `bin/` and its `COPY` lines from the image. `/usr/local/bin` comes before `/usr/bin` on `PATH`, so the role's `h` takes over before the image change lands. Template `h`, its completion, and `ansible-pull.service` from the role's variables, as the root role does, and drop `/etc/ansible-pull.conf`; the unit sets `ANSIBLE_CONFIG` itself until the move to the root. Update the role's README and MONITORING, and the `h` entry under "Contents" in `immutable/images/README.md`, which describe the file. Done 2026-11-28: the role templates `h` into `/usr/local/bin/h` and its completion into `/etc/bash_completion.d/`, `ansible-pull.service` sets `ANSIBLE_CONFIG` and names the checkout and playbook itself, `/etc/ansible-pull.conf` is removed, and the image no longer ships `bin/`. The role also depends on `nextdns` again, whose `dns-online.service` the unit waits for.
- [x] `dnf`: drop; OS updates come from images (Q6). Done 2026-11-28: `immutable/x1carbon18.yml` leaves it out.
- [x] `rpm_fusion`: drop. Images use no RPM Fusion (Q14): Flatpak apps bring their own codecs, and Steam comes from Flathub. Done 2026-11-28: `immutable/x1carbon18.yml` leaves it out.
- [ ] `btrfs`: ported 2026-12-08, with decisions made with the user that day. btrbk and btrfsmaintenance are in the image, in `scripts/base.sh`, since every host keeps its data on btrfs and runs the role: 496 KiB installed. They are installed without weak dependencies, leaving out btrbk's `mbuffer` and `pv` (470 KiB), which only its send and receive to backup targets use; btrbk's Perl modules are all in the base image already. The kickstarts create `~/.cache` and `~/.local/share/containers` as nested subvolumes, which keeps them out of the snapshots.
  - Snapshots of `/var/home` go in `/var/.btrbk_snapshots`, a subvolume in `var`, the direct port of `/.btrbk_snapshots`. `btrbk.conf` names both by absolute path, with no `volume` section, which btrbk.conf(5) allows, so nothing mounts the btrfs top level. Rejected: `/var/mnt` for a mount of the top level, `/var/home/.snapshots` nested in the subvolume it protects, a separate top-level `snapshots` subvolume at `/srv/snapshots` (an fstab mount and a kickstart change), and a top-level mount only while btrbk runs. Retention stays `24h 7d 4w`, hourly. The directory is `0700`, since snapshots keep files' old modes, and labeled `var_t`: a new subvolume's top directory is `unlabeled_t`, as desktop25's `/.btrbk_snapshots` is. `btrbk_subvolumes`, one absolute path per subvolume, replaces `btrbk_volumes`.
  - Scrub stays, monthly. Balance is dropped, and so is btrfsmaintenance's trim, for Fedora's `fstrim.timer`, which the image enables. Scrub's mount points: Fedora's default, `/`, is the composefs overlay on bootc, so it would scrub nothing, and `auto` takes each file system's first mount in `findmnt`'s order, `/etc` today, but `/sysroot` is on the same file system and read-only, and a scrub through it fails with `errno=30 (Read-only file system)`, checked in the VM. The role sets the first writable mount of each btrfs file system from the gathered mounts, `/etc` on a bootc host.
  - Tested 2026-12-08: `imgman test image --all` passed on every host, and `imgman test playbook x1carbon18` converged, with a second run changing nothing. In the VM, `btrbk run` created a read-only `home.20261208T062536-0600` in `/var/.btrbk_snapshots`, which `btrbk list snapshots` showed; a file in `~/.cache` was absent from it and one in the home directory present. `btrbk.timer` runs hourly and `btrfs-scrub.timer` monthly; a scrub through `/etc` covered the whole 10 GiB file system with no errors. The balance, trim, and defrag timers and `btrfsmaintenance-refresh.path` stay disabled, and `fstrim.timer` enabled.
  - Before the role reaches `main`, publish a `:stable` image with btrbk and btrfsmaintenance, or x1carbon18's next ansible-pull fails at the btrbk configuration's validation. Then check on x1carbon18 after the run.
  - On x1carbon18 on 2026-12-09, after the published image and the role arrived: `btrfs-scrub.timer` is active and waits for 2027-01-01, and `btrbk.service` had run once from its timer, leaving one snapshot. Left to check: snapshots keep coming hourly, about 24 a day.
- [x] `nextdns`: packages to the image; resolver configuration stays. The image already ships `systemd-resolved`, and the role writes only under `/etc` and `/usr/local/bin`, so porting it needs no image change. Copy the root role as of 2026-11-26, which added the per-link DNS-over-TLS drop-in. Done 2026-11-28: copied unchanged. In the VM, DNS goes to NextDNS over TLS, and short names under `odh3p.3246.win` resolve.
- [x] `tailscale`: package to the image; enablement, sysctl, and routes stay.
  Fedora packages it, so the image installs it with `scripts/base.sh`. Its
  state and cache directories under `/var` move to `tmpfiles.d`, which
  `bootc container lint` requires.
- [ ] `network_storage`: `nfs-utils` to the image; automounts and groups stay. Drop the `/source` mount: source code lives in git clones in `/srv/s` (Q19). `/srv` links to `/var/srv`, so fstab entries name the real mount point, such as `/var/srv/tier1`: on Fedora Atomic, an fstab mount point under the `/mnt` link failed where its `/var/mnt` path worked ([Team Silverblue issue 46](https://pagure.io/teamsilverblue/issue/46)). Everything else, people and scripts included, uses `/srv`. Confirm the mounts in the VM. The image already has `nfs-utils` and `cifs-utils`. On desktop25, `/srv/tier1` and `/srv/tier2` are mode `0775`, readable by every local user, the coding agent included, and the role creates its mount points with `0775`, where section 7 assumed `0770`. Decide while porting, and check the shares' top directories on odroidh3plus too. On hold since 2026-11-28.
- [x] `podman`: package to the image; enablement and groups stay. Done 2026-11-28: the base image ships Podman, and the role only enables `podman-auto-update.timer`.
- [ ] `docker`: packages to the image; enablement and groups stay. Only odroidh3plus needs it, as a dependency of `karakeep`.
- [x] `libvirt`: packages to the image, including QEMU, OVMF, the SPICE support that `imgman` needs, and `python3-libvirt` for `start-latest-snapshot`; enablement, groups, and `/var/lib/libvirt` stay. virt-manager comes from Flathub instead, as `org.virt_manager.virt-manager`, which virt-manager.org publishes (the Flatpak rule of 2026-12-05); it connects to the host's libvirt daemon. Optionally, set `chattr +C` on `/var/lib/libvirt/images` while it is still empty, so VM disks skip copy-on-write and compression. desktop22 keeps `/var/lib/libvirt` in its own subvolume only to exclude it from root rollbacks, which bootc hosts no longer do, so the kickstarts add no subvolume for it.
  - Done 2026-12-08, decided with the user that day. Every image runs `scripts/virtualization.sh`, since every host runs libvirt and imgman, odroidh3plus included: `libvirt-daemon-kvm` (QEMU, OVMF, swtpm, SPICE, `virsh`), `libvirt-daemon-config-network`, `python3-libvirt`, `python3-lxml`, `virt-install`, and `xorriso`, about 278 MiB installed. Graphical images also run `scripts/virt-viewer.sh` (37 MiB), for imgman's `machine gui`. Fedora's presets enable the modular daemons' sockets, so the role no longer enables `libvirtd`, which conflicts with them.
  - The packages create 30 directories under `/var`. The script lists `/var` before and after installing and generates `/usr/lib/tmpfiles.d/virtualization-var.conf` from the difference, with each directory's owner and mode, plus an `h` line that turns off copy-on-write for `/var/lib/libvirt/images` while it is empty (decided: VM disks are disposable, and fragmentation outweighs losing their checksums). The first lint also failed on `/run/gluster`, from the GlusterFS storage backend libvirt pulls in, and `/run/selinux-policy`, from the policy rebuild; the script removes both. No file in `/usr`, `/etc`, or `/opt` belongs to `qemu`, `tss`, or `libvirt`, so no group needs a fixed ID, unlike 1Password's: systemd-sysusers creates `libvirt` at boot.
  - `virt-install` is in the image for `rhel-lab`, whose `create_vms.yml` runs it as root with `--location` and `--initrd-inject`, which the Flatpak's sandboxed `virt-install` cannot do: it cannot read `/var/lib/libvirt`. Rewriting `rhel-lab` to inject its kickstart the way imgman does was considered and rejected: it means reimplementing `--location`, for about 20 MiB. `rhel-lab`'s `virtualization` role now skips its package installs on image-based hosts (`ansible_facts['pkg_mgr'] == 'atomic_container'`) and asserts that the image has the packages it needs; committed to `rhel-lab`'s `ansible_kickstart` branch as `fba3124` on 2026-12-08. On bootc hosts its checkout belongs in `/srv/s`.
  - The role adds `sean` to `libvirt`, creates `/var/lib/libvirt/images/isos` (`root:wheel`, `0775`), defines and starts the `default` and `isos` storage pools, which virt-manager's Flatpak needs because it cannot browse `/var/lib/libvirt`, installs `start-latest-snapshot`, and installs virt-manager from Flathub on graphical systems. Dropped: the `@virtualization` group, the unsigned virtio-win repository (1.75 GB installed; download the ISO when building a Windows guest), and the `libvirtd` enablement.
  - Tested 2026-12-08: `imgman test image --all` passed on every host, and `imgman test playbook x1carbon18` converged, then changed nothing. In the VM, the sockets are active, `sean` runs read-write `virsh` without sudo, the `default` network and both pools run and autostart, `/var/lib/libvirt/images` and `isos` carry `C`, the generated directories have their owners and SELinux labels, and the journal has no AVC denials. `rhel-lab`'s `create_vms.yml`, run as root with one headless server and the Fedora netinst ISO in place of the RHEL DVD, passed its image check and created `servera` with `--location` and `--initrd-inject`; it booted under nested KVM into Anaconda, which applied the kickstart and stopped only at the installation source, since the netinst ISO lacks the DVD's `AppStream`. Its new disks inherited `C`. On x1carbon18 on 2026-12-08, virt-manager's Flatpak listed both pools after its system connection was added once with File > Add Connection; the Flatpak does not add it on its own.
  - The `isos` pool stays (decided 2026-12-08). On desktop25, it held nine snapshot memory files (about 7 GiB) and eight DVD overlays, but the pool did not put them there: every snapshot there was an external one of a running guest from virt-manager's GUI, which puts the memory file in the directory of the guest's first disk with a file unless told otherwise, the DVD in `rhel-lab`'s guests, and libvirt gives every disk with a file an overlay beside it on each revert, the read-only DVD included. Without the pool, virt-manager creates one anyway when the DVD is picked, as it did on desktop25, and the Flatpak cannot pick it at all. `rhel-lab` now attaches the DVD after the hard disks, so memory files go beside the OS disk in the `default` pool; the guests' disk names were checked unchanged in the VM (`sda` to `sdd`, CDs `sr0` and `sr1`); committed as `7bb3807`. The small DVD overlays reverts leave in `isos/` are acceptable (decided 2026-12-08). Tested in the VM and rejected: `virt-install`'s `snapshot=no` on the DVD, which does not last, since libvirt drops it from a read-only disk's saved definition; and internal snapshots, which leave no files outside the guest's disks but pause the guest while saving its memory and do not work with UEFI guests.
- [x] `flatpak`: remotes and apps stay; they live in `/var`. Done 2026-11-28: the base image ships Flatpak with only Fedora's remote, and the role adds Flathub and Flatseal with the `flatpak` command, since the image had no `community.general`. Since 2026-12-05, the image installs it, and the role uses its `flatpak_remote` and `flatpak` modules. Since 2026-12-05, graphical apps that Flathub verifies, or that more than 25,000 people install a month, are Flatpaks under the install rules in `immutable/AGENTS.md`; from 2026-12-01 until then, Flatpak was only for trying software out. The role's `install` entry point, added 2026-12-05, installs other roles' apps, and imgman's test runs pass `flatpak_apps` as an empty list in extra variables, which override every role's list, so they install no apps, Flatseal included: the apps and their runtimes would download about 1.6 GB into every fresh VM. An extra variable rather than a test-only condition in the role, so the role's tasks stay as hosts run them (decided 2026-12-05).
- [x] `nodejs`, `python`, `dotnet`, `rust`: user space, through each language's own version manager (Q8), for `sean` and the coding agent (Phase 18). The image keeps only `python3`, which Ansible needs. Done for `sean` on 2026-11-28; the coding agent's installs follow in Phase 18. `fnm` installs Node.js 24 with `pnpm` through corepack, and `bun` comes from its release; `uv` installs `ruff`, `ty`, and `pyrefly` as tools; `rustup` installs the stable toolchain; and the .NET SDK unpacks into `~/.dotnet`. Every download is pinned and checksummed, and each runtime adds itself to the graphical session's `PATH` through `~/.config/environment.d`. `dotnet` was missing from this list's dependency audit: the `cli` role depends on it for Mason's Roslyn language server.
- [x] `nodejs`, `python`, `dotnet`, `rust`: move to mise (Q8, decided 2026-12-01), one role at a time, starting with `nodejs`. Done for `sean` on x1carbon18 on 2026-12-05, with each role's old install removed by hand; the coding agent's installs follow in Phase 18. Each was checked in a container or the x1carbon18 VM on 2026-12-01.
  - The `mise` role installs mise through `pinned_install` (done: 2026.12.0, with its bash completion). It also writes, once for every user, `/etc/mise/config.toml`, with `auto_install = false` so a cloned repository cannot make mise download what it names, and `idiomatic_version_file_enable_tools = ["node"]` so `.nvmrc` and `.node-version` keep working; `/etc/profile.d/mise.sh`, which puts `~/.local/share/mise/shims` on shells' `PATH`; and `/usr/local/lib/environment.d/60-mise.conf`, which does the same for the desktop session, where systemd expands `$HOME`. Not `/etc/environment.d`: PAM reads it too, without expanding variables, and a file there broke `PATH` for every login, `su`, and `sudo` session in the VM on 2026-12-03.
  - Each runtime role stays single-user, for `user`. It pins its versions in its own `/etc/mise/conf.d/<role>.toml`, which mise reads for every user; writes one-line completion loaders, such as `source <(npm completion 2>/dev/null)`, to `/usr/local/share/bash-completion/completions/`, which run whichever version is active in the current directory; and runs `mise install` as `user` from the home directory, changed only when `mise install --dry-run-code` exits 1. A `tasks_from: install` entry point in the `mise` role holds that check-and-install pair, for the runtime roles and the agent's role (Phase 18).
  - `nodejs`: `node`, `bun`, and `pnpm` as mise tools. Moved 2026-12-03, with the `mise` role's configuration for every user and its `install` entry point; mise checks Node.js against its GPG-signed checksums and `pnpm` against its GitHub attestations, and `bun` against its release's checksums, with no lockfile (decided 2026-12-03). pnpm no longer comes through corepack: corepack's `pnpm` exists only in Node versions that bundle corepack, and Node 25 and later do not, so a project on Node 26 had no `pnpm`. Running on x1carbon18 on 2026-12-05, with `fnm`, `~/.bun`, and their session files and completions removed by hand.
  - `python`, `rust`, `dotnet`: moved 2026-12-05 and tested in the VM. `python` pins `uv`, `ruff`, and `ty`, release binaries from the aqua registry; Pyrefly is dropped for ty, which Neovim and Emacs also run, from Mason, as their language server. `rust` pins the toolchain with the `minimal` profile, `clippy`, and `rust-src`; mise installs rustup into `~/.cargo/bin` and makes the toolchain its default, and the `mise` role lets mise read `rust-toolchain.toml`, so its shims and rustup's proxies, which interactive shells put first, select the same toolchain. `dotnet` pins the SDK in one directory per user and sets `DOTNET_ROOT` there, in `/etc/profile.d` and `/usr/local/lib/environment.d`, for app hosts such as Mason's Roslyn server. `50-local-bin.conf` moved from `python` to `cli`.
  - The completion rules get an exception for tools mise manages, in "Shell completions" in `immutable/AGENTS.md`: loaders instead of files generated once per version, since the version depends on the directory. Done 2026-12-03.
  - On x1carbon18, which ran the current roles, remove each role's old install by hand when it moves: for `nodejs`, `~/.local/bin/fnm`, `~/.local/share/fnm`, `~/.bun`, `~/.config/environment.d/60-fnm.conf` and `60-bun.conf`, and their generated completions. `dotfiles/bash/.bashrc` keeps its `fnm`, `cargo`, `dotnet`, and `bun` lines, each conditional on its tool, for the traditional hosts.
- [x] `cli`: rewrite for pinned installs into `/usr/local`, shared by every user (D4); drop package tasks. Done 2026-11-28 (Q7): ten release builds through `tasks/release_tool.yml`, since moved into the `pinned_install` role (2026-11-29), `pyroclear` through `cargo`, and the bash dotfiles linked over a new home directory's defaults. The image adds `gcc`, `inotify-tools`, and `plocate` in `scripts/base.sh`; `abduco` and `xsel` are dropped. Changed 2026-12-01: `fd`, `bat`, `ripgrep`, and `fzf` come from the image instead, since any recent Fedora version of them will do (Q7), and pyroclear is a pinned release from a fork. Changed 2026-12-05: `integration_links` link Neovim's desktop entry, icon, and man page, gh's man pages through a glob, and mise's man page into `/usr/local/share`. Pandoc, there only for Emacs, joined it on 2026-12-05.
- [x] `pyroclear`: a pinned release from a fork. Upstream publishes no binaries, and the effects of its PR 16 (`wave`, `vortex`, `explosion`, and `random`) will not be merged upstream, by its author's choice. The fork fast-forwards to PR 16 and adds a release workflow that builds a static musl binary; the `cli` role then installs it with `pinned_install` instead of `cargo install`. Done 2026-12-01: `seantwie03/pyroclear` v1.3.0, which keeps every config key and flag kitty-demo uses; the `cli` role no longer depends on `rust`.
- [x] `ai`: user-space installs stay, for `sean` and the coding agent (Phase 18); drop global `npm` installs. Claude Code and Codex update themselves, so a bespoke task runs each one's own installer once into the user's home. On hold since 2026-11-28. Done for `sean` 2026-12-09, decided with the user that day; the coding agent's installs follow in Phase 18.
  - All four agents release about daily and update themselves, so each comes from its vendor's installer, run once as the user from the home directory when its command is missing: Claude Code (`claude.ai/install.sh`), Codex (`chatgpt.com/codex/install.sh`, replacing the npm package), OpenCode 2 (`opencode.ai/v2/install`, replacing version 1's `opencode-ai` npm package), and the Antigravity CLI (`antigravity.google/cli/install.sh`). Codex's installer adds `~/.local/bin` to a shell startup file when it is not on `PATH`, and OpenCode's adds `~/.opencode/bin` unless given `--no-modify-path`; the user's startup files are the repository's bash dotfiles, so the role runs the installers with `~/.local/bin` on `PATH` and passes OpenCode's flag, then links `~/.local/bin/opencode` to `~/.opencode/bin/opencode`. OpenCode's installer, unlike the others, checks no checksum.
  - mise was considered and rejected, after a test in the x1carbon18 VM: installed by mise, `codex update` and `opencode upgrade` each report that they cannot detect the installation method, and mise's registry has no Claude Code or Antigravity CLI. Pinning versions in mise would mean a version bump every day or so; `latest` with a scheduled `mise upgrade` would cover only Codex and OpenCode.
  - Dropped: `agy_acp_server`, the Antigravity ACP server for Emacs's agent-shell, which the user tried but never used; the Emacs configuration in this repository had no agent-shell setup, and no agent-shell package was installed. The root role keeps installing it on the traditional hosts (decided 2026-12-09). Changed 2026-12-22: the Emacs configuration now sets up agent-shell, which runs the Antigravity CLI's built-in server, `agy acp`, so the root role no longer installs `agy_acp_server` either. Also dropped: the `gemini-cli is absent` task and the role's `nodejs` dependency.
  - Tested 2026-12-09: `imgman test playbook x1carbon18` converged in 145 s, about 10 s more than without the role, then changed nothing. In the VM, as `sean`, all four agents run from `~/.local/bin`; `codex update` updated Codex in place, and `opencode upgrade`, `agy update`, and `claude update` each recognized its installation and reported it current; no installer edited `.bashrc` or `.bash_profile`; and the role's home directories are `0700`. On x1carbon18 on 2026-12-09, after the playbook ran, all four agents were available.
- [ ] `fonts`: rewritten 2026-12-06 after an inventory of what the root role installs, which came to about 7.7 GB on desktop25. Only Iosevka Curly stays, as a pinned release of upstream's hinted TTF package, 34.9.2, through `pinned_install`. To install it, `pinned_install` gained tools with no commands (`links` is optional, except for a `binary`) and an `integration_links` source of `.`, which links the whole version directory as `/usr/local/share/fonts/iosevka-curly`.
  - Fontconfig rescans the linked directory after a version bump, because the new version's directory has its own modification time. Checked in the x1carbon18 VM by switching `current` to a copy with a new modification time: `FC_DEBUG=16` showed `sean`'s cache rewritten. The system cache, `/usr/lib/fontconfig/cache`, is read-only in the image, so the role runs no `fc-cache`.
  - Dropped: the seven Nerd Fonts (Iosevka, IosevkaTerm, ZedMono, M+, UbuntuMono, Monofur, and Symbols Only). Kitty bundles Symbols Nerd Font Mono, Fedora's package included, so Neovim's icons render in Kitty with no Nerd Font installed; checked on x1carbon18 with a `printf` of Nerd Font code points. The others served only the niri and Hyprland configs, Emacs's fallbacks, or nothing. Two return as plain fonts, the user's choices to switch Kitty to (decided 2026-12-06): Ubuntu Mono, as Canonical's 0.83 zip of the classic Ubuntu family (2.1 MB, against 28 MB unpacked for the Nerd Font), and M+ 1 Code, as its variable TTF pinned at a commit (3.9 MB, against 310 MB unpacked for Nerd Fonts' M+ package), since upstream publishes no releases, only files in its 1 GB repository. For it, `pinned_install` gained a `file` format: one download that is not a program, saved `0644` under the name its `file` field gives. Testing Ubuntu Mono in the VM found that `pinned_install` kept an archive's own modes: the zip stores its fonts `0600` in a `0700` directory, so only root could read them and `sean`'s fontconfig skipped them. It now unpacks every archive readable by every user and writable only by root (`u+rwX,go+rX,go-w`).
  - Also dropped: the whole Google Fonts repository (2.8 GB, an unpinned zip of `main`, used by nothing found), the `git` clones of Adobe's Source Sans, Serif, and Code Pro (1.1 GB; Fedora packages the same versions at 1 to 12 MB each, for the image if ever needed), Noto Color Emoji (Kinoite ships it), and the commented-out Microsoft fonts.
  - Rejected: the `peterwu/iosevka` COPR. One packager rebuilds each release from source, and the COPR keeps only its two latest builds, so a version cannot be held. It would also add 620 MB to the image, with each image build bringing whatever version is newest.
  - Web pages, checked 2026-12-06 in headless Chrome on 31 developer and tech sites, in the x1carbon18 VM and on desktop25, through the DevTools protocol's platform fonts per node: no page in the VM fell back to anything worse than Liberation or Noto, and most sites serve their own web fonts. The image adds the fonts sites name without serving them that Fedora packages (`scripts/fonts.sh`, 19 MiB installed, decided with the user): Cascadia Mono, Stack Overflow's code font; Roboto, which many sites' system font stacks name before Helvetica and Arial, such as dev.to, Wikipedia, and Reddit; and Lato, which saved Red Hat Training pages name with Roboto. Those pages embed Red Hat's own fonts, so Fedora's Red Hat font packages would change nothing. What remains are Microsoft and Apple fonts with no free stand-in: Consolas in many code blocks becomes Liberation Mono, and Hacker News's Verdana becomes Liberation Sans. desktop25 rendered some pages worse than the VM: its Google Fonts copy makes `monospace`, `sans-serif`, and `system-ui` resolve to Noto Sans Arabic.
  - On x1carbon18 on 2026-12-08, the fonts worked after the run, with the image that adds Cascadia Mono, Roboto, and Lato.
  - Left to check: the web font check used Chrome; the Firefox Flatpak matches fonts through its runtime's fontconfig, with the host's fonts mounted in, and is unchecked.
- [x] `onepassword`: RPMs and signing key to the image (`scripts/onepassword.sh`); the runtime role keeps only the app's autostart. The script installs to `/opt/1Password`, part of the image since D9, creates the three groups with fixed system IDs and declares them in `sysusers.d`, and fills the polkit policy's owners with UID 1000; see "1Password" in `images/README.md`. Checked in the VM: the setgid helpers resolve to their groups, `op` runs, and the installed polkit policy names UID 1000 as its owner. No 1Password account signs in to a VM, so the signed-in checks run on the hardware, in the runbook's "Check": unlock with the system password, `op` app integration, and fill in Chrome.
- [x] `devops`: Vagrant packages to the image; Terraform and the AWS CLI move out of the image under the install rules, Terraform through mise, since projects pin its version. Dropped 2026-12-09, decided with the user: nothing it installed is needed system-wide. Vagrant is unused, since `rhel-lab` creates its VMs with `virt-install`. Terraform, the AWS CLI, and ShellCheck are per-project tools: a project that uses one pins it in its own `mise.toml`, and `mise install` in the project installs it, since the `mise` role turns off automatic installs. mise's registry has all three, through aqua (`aqua:hashicorp/terraform`, which also reads `.terraform-version`, `aqua:aws/aws-cli`, and `aqua:koalaman/shellcheck`). No overlay role replaces it, and `immutable/x1carbon18.yml` leaves it out. This repository pins ShellCheck 0.12.0 in `immutable/mise.toml`, for the image scripts' check in `images/README.md`; tested in the x1carbon18 VM on 2026-12-09: as `sean`, `mise trust` and `mise install` in the checkout installed it, `shellcheck images/scripts/*.sh` passed, and outside the checkout mise has no `shellcheck`. On x1carbon18 the same day, `mise trust` and `mise install` worked. A `mise.lock` was considered and declined (2026-12-09): ShellCheck publishes no checksums or signatures and its GitHub release is not immutable, so the version pin alone does not pin the downloaded bytes, which a lockfile's checksum would.
  - On x1carbon18 on 2026-12-09, the user moved `~/s` to `/srv/s` by hand, with `~/s` linking to it. Unless it is a subvolume in btrbk's list, which Phase 18's `/srv/s` item adds, its code has no hourly snapshots: btrbk snapshots only `/var/home`.
- [ ] `gui`: written 2026-12-05 under the install rules, decided app by app with the user that day.
  - Kitty is a pinned release through `pinned_install`, since teaching depends on it and its upgrades must be chosen: its official bundle, `kitty-<version>-x86_64.txz`, checked against Kovid Goyal's signature when pinned, with its desktop entries, icons, and man pages linked by `integration_links`, bash completions it generates for `kitty` and `kitten`, and the dotfile links. It is not on Flathub.
  - Firefox, Inkscape, qBittorrent, Haruna, and Skanpage come from Flathub, through the `flatpak` role's `install` entry point. Haruna, KDE's player, built on libmpv, replaces mpv; Skanpage replaces Simple Scan, which stays the fallback if Skanpage's Flatpak cannot find the scanner.
  - The image removes Kinoite's Firefox RPM (`scripts/remove-firefox.sh`); Fedora's default browser settings already name the Flatpak's `org.mozilla.firefox.desktop`.
  - Zoom goes in the image (`scripts/zoom.sh`), to `/opt/zoom`: its tarball cannot run from `/usr/local`, because `zoom` and its screen-sharing helper `cpthost` look for files under `/opt/zoom`, and nixpkgs mounts Zoom there for the same reason. Zoom's Flatpak is unverified, with about 23,700 installs a month. The script pins 7.2.5.6661 by checksum and checks its signature with Zoom's key, which is sign-capable since Zoom's 2026 rotation, so the root role's `--nosignature` workaround is gone. Google Chrome stays in the image with 1Password: 1Password's documentation says its Flathub release "isn't directly maintained by 1Password" and, being sandboxed, supports neither browser integration, CLI integration, nor the SSH agent.
  - Printing needs nothing: Kinoite ships CUPS, Avahi, driverless printing, `sane-airscan`, and KDE's printer settings, and Fedora's presets enable `cups.socket`, `cups.path`, and `avahi-daemon`.
  - Dropped: VS Code and VS Code Insiders, JetBrains Toolbox, `system-config-printer`, and the task removing Piper. tldraw offline is left out for now: its AppImage needs FUSE 2's `libfuse.so.2`, which the image lacks, so adding it means `fuse-libs` in the image or `pinned_install` unpacking AppImages with `--appimage-extract`. Solaar is left out for now, as it is rarely used: its Flatpak asks for `devices=all`, so it would work without an image change, with its udev rule granting access to Logitech `hidraw` devices written to `/etc/udev/rules.d` by Ansible; revisit with desktop22, where the G502 mice are.
  - Tested 2026-12-05: `imgman test image --all` passed on every host with Zoom added and Firefox removed, and `imgman test playbook x1carbon18` converged (103 s, then 37 s with nothing changed). In the VM, Kitty 0.51.1 runs, its links, man pages, and completions resolve, and the dotfile links point at `x1carbon18.conf`. The test installed no Flatpaks, as intended; run by hand without imgman's override, the `install` entry point installed Haruna, its KDE runtime, the GL drivers, and the codecs extension from Flathub in 30 s, and a second run changed nothing. Both tests passed again after the `flatpak` role moved to `community.general`'s modules, with Haruna installed in 22 s.
  - On x1carbon18 on 2026-12-05, after the playbook ran, Kitty's menu entry worked, but its icon appeared in the menu and taskbar only after logging out and in. KDE apps list a theme's icon directories when they load it (`kicontheme.cpp` adds only directories that exist then), and the run created `icons/hicolor/256x256/apps` and `scalable/apps` under `/usr/local/share` during the session. `pinned_install` now notifies a handler whenever it creates integration links, which sends each logged-in session's bus `org.kde.KIconLoader.iconChanged`, the signal System Settings sends when the icon theme changes; KDE apps then rebuild their icon loader. Checked in the VM: the handler runs with nobody logged in, and a session bus started with `loginctl enable-linger` received the signal when Kitty's icon links were recreated.
  - Before Firefox's first launch on x1carbon18, copy `~/.mozilla/firefox` to `~/.var/app/org.mozilla.firefox/.mozilla/`, unless Firefox Sync holds everything: the Flatpak keeps its profile there and starts empty otherwise.
  - Left to check on x1carbon18: the Flatpaks install and start, Firefox is the default browser, a new icon directory appears without logging out (delete Kitty's two icon links and their directories, then run the playbook), Zoom's capability test above, and scanning with Skanpage.
- [x] `emacs`: Emacs to the image (`scripts/base.sh`, on every image, since Emacs is used on headless hosts too): GNU publishes no Linux build of it, and the alternatives, a build of our own or conda-forge environments, were rejected on 2026-12-05. Pandoc, which only Emacs uses, is a pinned release in the `cli` role. Emacs's configuration moves into the `cli` role, beside Neovim's: the `~/.config/emacs` links and the `emacsclient` desktop entry, now installed on every host. Done 2026-12-05. The root `emacs` role stays for the traditional hosts, where `gui` and `orbit` depend on it.

### desktop22

The roles desktop22 adds to x1carbon18's.

- [ ] `wifi`: NetworkManager and firmware to the image. The role only installs
  packages, so it goes away; Kinoite already ships them, which is why
  x1carbon18 needs no `wifi` role.
- [ ] `ai_health_monitor`: system user to the image; sudoers, logrotate, scripts, and units stay. Rename the user `smn-health-bot3246`, following Phase 18's naming.
- [ ] `gaming`: Steam from Flathub (Q14); Wine and udev rules to the image;
  user configuration stays. Mount the games SSD at `/srv/games`, with
  `/var/srv/games` in fstab, as `network_storage` does; no role manages that
  mount today.

### desktop25

No roles beyond desktop22's.

### odroidh3plus

- [ ] `nfs`, `smb`: server packages to the image; exports, shares, and services stay. Phase 15 retires the `/source` export or moves it under `/srv` (Q19).
- [ ] `karakeep`: the compose project stays; it lives under `/opt/karakeep`
  today (Q1).
- [ ] `orbit`: to be audited.
- [ ] `retrogaming`, `autologin`: `cage` and the frontend go to the image or
  user space, to be audited; the getty drop-in stays.

## Docs to replace

Each of these describes the traditional setup. Write its replacement under
`immutable/` at the same path.

- [ ] `README.md`: Getting Started, Automation Workflow, the `dnf-automatic`
  paragraph, the `h` table, and `/opt` paths.
- [ ] `AGENTS.md`: commands using `/opt`; the signing-key and service
  conventions assume runtime package installs.
- [ ] `.agents/skills/add-scheduled-job/SKILL.md`: examples point at the `dnf`
  role.
- [ ] `.agents/skills/check-homelab-host/SKILL.md`: DNF update checks.
- [ ] README and MONITORING files of every refactored role.
- [ ] `docs/devices/<host>/<host>.md` for each migrated host.
- [ ] `dotfiles/bash/.bash_functions`: the `rmt` comment mentions `/source`.

## Open questions

| #   | Question                                                                     | Blocks   |
|-----|------------------------------------------------------------------------------|----------|
| Q3  | Universal Blue modules (D3): certificate provenance, how quickly matching    | Phase 6  |
|     | modules follow Fedora kernel updates, and what builds do in between.         |          |
| Q5  | Publishing (D5): retention. The tags are decided: `:stable`, which every     | Phase 7  |
|     | host tracks and CI moves to a build once it passes its VM tests, plus a      |          |
|     | date-and-commit tag per build.                                               |          |
| Q12 | odroidh3plus cutover: downtime for NFS clients, keeping `/srv` on its own    | Phases 9 |
|     | volume, and moving its services. `/opt` is read-only on bootc hosts (Q1):    | and 15   |
|     | where does karakeep's compose project, now in `/opt/karakeep`, live? When    |          |
|     | does the server apply staged OS updates, given that workstations apply them  |          |
|     | only at a reboot you do (Q6)?                                                |          |
| Q13 | Switching desktops replaces `/usr` but not configuration in home             | Phase 8  |
|     | directories. What does a clean switch require?                               |          |
| Q17 | Image signing: CI signs published images without a long-lived key (cosign    | Phase 7  |
|     | keyless signing with GitHub Actions' identity), and hosts enforce a          |          |
|     | signature policy for `ghcr.io/seantwie03`, switching to it with              |          |
|     | `bootc switch --enforce-container-sigpolicy` after an install that used      |          |
|     | `--no-signature-verification`. Until then, hosts track unsigned images,      |          |
|     | protected by the GHCR account's two-factor login.                            |          |
| Q18 | Disk encryption for desktop22, desktop25, and odroidh3plus, decided per host | Phase 10 |
|     | ([D8](../docs/architecture.md#d8-full-disk-encryption)). An encrypted        |          |
|     | desktop or server unlocks with TPM2 automatic unlock. The games SSD and the  |          |
|     | `/srv` volume survive installs unencrypted unless reformatted and restored,  |          |
|     | and a headless server whose automatic unlock breaks after a firmware update  |          |
|     | waits at a passphrase prompt.                                                |          |

## Answered questions

| #   | Answer                                                                                     |
|-----|--------------------------------------------------------------------------------------------|
| Q1  | Kinoite links `/opt`, `/srv`, `/usr/local`, `/home`, `/mnt`, and `/root` into `/var`.      |
|     | Images replace the `/opt` link with a directory, as fedora-bootc ships it, so packages     |
|     | that install to `/opt` update with the image. Every bootc host keeps the checkout at       |
|     | `/var/lib/homelab-automation`, the image adds no top-level directories, and runtime roles  |
|     | create the directories under `/srv`. fedora-bootc links `/srv` but ships `/usr/local` as   |
|     | a read-only directory, which the server image replaces with a link. Recorded in            |
|     | [D9](../docs/architecture.md#d9-opt-in-the-image) and the                                  |
|     | [filesystem table](../docs/architecture.md#filesystem).                                    |
| Q2  | KDE builds on `quay.io/fedora/fedora-kinoite`, published by Fedora release engineering.    |
|     | `quay.io/fedora-ostree-desktops/kinoite` is the Atomic Desktops SIG's CI channel for the   |
|     | same composes, with dated tags and sigstore signatures. The official repository has only   |
|     | the major-version tag and no signatures, so builds pin by digest when publishing starts    |
|     | (Q5). Recorded in [D2](../docs/architecture.md#d2-one-base-image-per-desktop).             |
| Q4  | Each host is installed by a kickstart file whose `ostreecontainer` directive installs the  |
|     | host's image directly, with the disk layout declared in the file. VM test disks are        |
|     | installed with the same kickstarts, from images built locally and served by the test       |
|     | registry, so kickstart development starts in Phase 2. A host's hardware install waits      |
|     | until its kickstart and image pass in a VM. Recorded in Phases 2, 3, and 10.               |
| Q6  | Workstations download and stage OS updates in the background and apply them only at the    |
|     | next reboot you do; nothing reboots them on their own. bootc's stock update timer, which   |
|     | reboots to apply, is not used as shipped. The server's policy is part of Q12. Recorded in  |
|     | Phase 3.                                                                                   |
| Q7  | Everyday tools follow D4: a tool whose version matters becomes a pinned download in        |
|     | `/usr/local`, installed by the `cli` role. Tools with no release build, such as `dig`      |
|     | (`bind-utils`) and `tree`, and tools fine at whatever version Fedora packages, such as     |
|     | 7-Zip, go into the image, where each image build keeps them current; changed 2026-12-01    |
|     | from release builds only, to save version bumps. The login shell is bash, which the image  |
|     | already ships.                                                                             |
| Q8  | Language runtimes (`nodejs`, `python`, `dotnet`, `rust`) live in user space, so            |
|     | per-project versions and updates need no image build. Each user that needs them, `sean`    |
|     | and the coding agent, gets its own install. Changed 2026-12-01: mise installs them, Rust   |
|     | through rustup, in place of each language's own version manager, after a prototype in the  |
|     | VM. The image keeps only `python3`, which Ansible needs.                                   |
| Q10 | Images: the VM harness runs a registry container on `127.0.0.1:5000`, which the VM reaches |
|     | at `10.0.2.2:5000`, and the test disk tracks a tag there. Checkout: `imgman test playbook` |
|     | copies the working tree into the VM over SSH. Recorded in `immutable/images/README.md`.    |
| Q11 | Claude Code finds skills under `immutable/` only after a session touches a file there.     |
|     | Codex finds them only when started inside `immutable/`. Skills go in the root              |
|     | `.agents/skills/`; see the exceptions under                                                |
|     | [how the overlay works](#how-the-overlay-works).                                           |
| Q14 | Images use no RPM Fusion. Flatpak apps, including Firefox, bring their own codecs, Steam   |
|     | comes from Flathub, and hardware video decoding uses what Fedora ships. Recorded in the    |
|     | role checklist.                                                                            |
| Q15 | Workstations run no SSH server: images leave `sshd.service` disabled, as Kinoite ships it, |
|     | and no role enables it. desktop22 runs one today, so it loses it at its cutover.           |
| Q16 | x1carbon18 is not replaced. It stays a workstation and is the first bootc host, on         |
|     | `workstation-kde` with LUKS2 and TPM2 + PIN. Recorded in the scope table and Phase 3.      |
| Q19 | Source code lives in git clones, pushed and pulled through GitHub by hand: in `/srv/s` on  |
|     | bootc workstations, shared by `sean` and the coding agent (Phase 18), and in `~/s` on      |
|     | traditional hosts until their cutover. No bootc host mounts `/source`. Over Tailscale off  |
|     | the LAN, NFS was too slow for `pnpm dev`, and a shared checkout never carried agent        |
|     | sessions between hosts. Context that outlives a session goes in plan files, specs, or      |
|     | `AGENTS.md`, committed with the code, and sessions stay short, so nothing syncs agent      |
|     | state. Recorded in the filesystem table, the role checklist, and Phases 15 and 18.         |
