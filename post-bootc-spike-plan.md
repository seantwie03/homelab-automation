# Post-bootc-spike plan

## Decision

The homelab stays on standard Fedora, with ansible-pull and this repository's roles. The bootc spike under `immutable/` got x1carbon18 running from a bootc image with every role ported except `network_storage`. That experience showed the cost of an image-based OS for workstations whose software changes often: every program costs either deliberation, to keep it out of the image, or an image rebuild, VM tests, a download, and a reboot of every host, to put it in. `immutable/docs/pros_cons.md` has the full assessment.

The spike's final state, with imgman, the images, the kickstarts, the overlay roles, and the migration plan, is commit [`dd6fba5`](https://github.com/seantwie03/homelab-automation/commit/dd6fba5a6ea864a85a10af90ba53fdeb99fd3062) (2026-12-10). Everything under `immutable/` is removed at the end of this plan, but stays readable in that commit.

## Goals

- Document the spike thoroughly, so that a redo in a couple of years starts from what was learned rather than from zero.
- Bring the spike's improvements into the root roles, including what the coding agent's users need beside `sean`.
- Keep the workflows the spike introduced: a VM for every host to test changes in, and capability tests.
- Install each host from the same kickstart as its VM: the desktops are reinstalled from theirs when they move to Fedora 45, so each VM matches its host exactly.
- Leave no spike code in the repository.

## Order

The VM test loop and the rest of the workflow work, steps 8 and 9, come last, decided 2026-12-22: the edge cases of VMs that stand in for real hosts, such as a VM that shares its host's hostname and reaches the real NFS shares and tailnet, cost more for now than the VMs save. Until then, changes are tested on the hosts themselves, x1carbon18 first. x1carbon18 was reinstalled by hand from Fedora 45's KDE ISO (step 5). `immutable/` is deleted once its role improvements are ported. The desktops' reinstall with Fedora 45 must finish before Fedora 44's end of life on 2027-06-02; if step 8's kickstarts are not ready by then, the desktops are reinstalled by hand, as x1carbon18 was. odroidh3plus was upgraded from Fedora 43 to 44 by 2026-12-22, without a rehearsal; its upgrade to 45, in step 8, has no rush, and must finish before Fedora 44's end of life on 2027-06-02.

## 1. Document the spike

`docs/bootc-spike-2026.md`.

- [x] Tag commit `dd6fba5` as `bootc-spike-2026` and push the tag. A tag names the spike's final state and keeps it reachable on GitHub whatever later happens to `main`. The spike's early planning is on the `immutable` branch, last commit `35aefb3` (2026-09-26), which a second tag, `bootc-spike-2026-planning`, keeps too. The document links to the tags rather than to bare commits. Done 2026-12-11: both tags are on GitHub, pushed over SSH as `h c` pushes, since `origin` is ansible-pull's HTTPS URL.
- [x] What was built and why: the goals, the architecture decisions (D1 to D9), the images and their build scripts, the kickstarts, imgman, the overlay roles, and the install rules, each linked to its files in commit `dd6fba5`.
- [x] What was learned: the findings from building, testing, and running x1carbon18, such as the `/var` and `/run` lint rules, the `/opt` and fixed-group requirements, Flatpak sandbox limits, the image layer costs, and the problems the VM tests caught.
- [x] Why the spike ended: the pros and cons, folded in from `immutable/docs/pros_cons.md`, including the Distrobox, Nix, and standard Fedora analyses.
- [x] Redoing the spike: where to start, what to re-check in a couple of years (bootc, composefs, rechunking, CI publishing and signing, NVIDIA modules, Flatpak integration, and the cost of an image change), and what made this attempt painful.
- [x] Two inventories that become this plan's checklists: the role improvements to port (step 4), and the workflow ideas to keep (steps 8 and 9). Done 2026-12-11: [`docs/bootc-spike-2026.md`](docs/bootc-spike-2026.md), with every link at the tags.

## 2. Install rules

- [x] The root `AGENTS.md` asks, before choosing a source, who controls the program's version. The spike's mise, self-updating, and Kitty rules answer that question, not where a program comes from, so they sit before the priority list rather than in it. Decided 2026-12-22:
  - The project: a development tool whose version differs between projects, such as Node.js, Python, or .NET, goes through mise, declared in the project's `mise.toml`. Rust goes here too, although rustup updates it.
  - The program: a tool that updates itself, such as Claude Code, is installed once into the user's home with its vendor's installer. The task never pins a version, since pinning would undo every update.
  - The host: everything else, one version for every user, from the priority list.
- [x] The root `AGENTS.md` adopts the install priority list for programs whose version the host controls, taking each program from the highest source that has it:
  1. Fedora's repositories.
  2. Official repositories from the application vendor.
  3. A pinned release from the official source through the `pinned_install` role, or a verified Flatpak.
  4. A community COPR.
  5. A community Flatpak with more than 20k installs per month.
  - When the host must choose when a program upgrades, such as Kitty, which teaching depends on, prefer a pinned release over a Flatpak, since Flatpak updates the apps it installs.
  - A vendor's repository follows the root `AGENTS.md`'s repository signing key conventions.
- [x] Carry over the `immutable/AGENTS.md` rules that still apply on standard Fedora, such as `0700` directories in home directories, the shell completion exception for mise, `/usr/local` for tools every user shares, and the home directory rules for tools that update themselves. Done 2026-12-22: the root `AGENTS.md`'s Install Rules section, and the mise exception in its Shell Completion Conventions. The rest of `immutable/AGENTS.md` was reviewed the same day and is not carried over: its bootc-only rules, and the general ones (no `pip` or `npm -g` installs outside a home directory, no directories directly under `/`, a package belongs to the role that needs it, `playbook_path` and `dotfiles_path` instead of literal paths, and its documentation rules).

## 3. Staged updates

Each host's update cadence becomes configurable in the root `dnf` role. odroidh3plus keeps weekly updates applied live, with automatic reboots. The workstations move to monthly updates that are staged automatically and install during the next reboot, before the desktop starts, so the running system never changes underneath you, as it did when a live NVIDIA driver update broke the session before a class. Patching stays automatic; only its moment moves to a reboot.

- [ ] Per-host variables: `dnf_update_mode`, `live` or `offline`; `dnf_update_schedule`, a systemd calendar expression, weekly by default (`Tue *-*-* 23:00:00`); and `dnf_automatic_reboot`, for `live` mode only.
  - odroidh3plus: `live`, weekly, `when-needed`, as today.
  - desktop22, desktop25, and x1carbon18: `offline`, on the first Tuesday of each month (`Tue *-*-01..07 23:00:00`).
- [ ] `offline` mode: a timer on the schedule stages the update. `dnf5 upgrade --offline --refresh -y` downloads the updates and stores the transaction, overwriting any stored one. `DNF_SYSTEM_UPGRADE_NO_REBOOT=1 dnf5 offline reboot -y` then marks it ready and creates the `/system-update` symlink without rebooting. At the next boot, `dnf5-offline-transaction.service` applies it in `system-update.target` and reboots into the updated system. A notification tells a logged-in user that updates will install at the next restart.
- [ ] Re-staging: a re-staged transaction must be armed again, since dnf5 refuses at boot one that is not marked ready. dnf5 also invalidates a stored transaction when any package changes before it runs, such as with a manual `dnf install` or a package task in ansible-pull. A daily check re-stages and re-arms an update that was invalidated or disarmed, until the month's update is applied.
- [ ] Rebooting without updating: removing `/system-update` disarms the update and keeps the stored transaction. While armed, any reboot applies it, KDE's Restart included. `h` gains commands to apply the update now, reboot without applying it, and show its status; `dnf5 offline clean` discards it.
- [ ] Snapper: a drop-in on `dnf5-offline-transaction.service` takes a snapshot before the transaction and one after it. dnf5 reboots from inside the service when the transaction ends, which would skip the second snapshot, so the drop-in sets `DNF_SYSTEM_UPGRADE_NO_REBOOT` and reboots itself after taking it.
- [ ] Decide whether Google Chrome, which comes from Google's DNF repository, keeps a weekly live update of its own, since monthly patching delays its security fixes up to a month. Firefox, a Flatpak, updates separately.
- [ ] Verify on x1carbon18 before the other hosts run it, since the VMs wait until step 8: staging without a reboot, re-staging over a stored transaction and arming it again, invalidation by a package change and the daily re-staging, rebooting without updating and arming again, both snapshots, the notification, and, on odroidh3plus, live mode. The NVIDIA module build during an offline transaction needs desktop22 or desktop25 itself.
- [ ] Document the update routine in the `dnf` role's README and MONITORING, including `dnf5 offline status` and `dnf5 offline log --number=-1`.

## 4. Port the role improvements

One role at a time, on the hosts themselves until the VM test loop exists (step 8), x1carbon18 first where the role applies to it: port the role, run the host's playbook twice with `h test`, expecting no changes on the second run, and inspect the host over a shell. Then the role reaches `main`.

- [ ] Port in dependency order: `pinned_install` and `mise` first, then the roles that use them, such as `cli`, `nodejs`, `python`, `rust`, and `dotnet`, then the rest from step 1's inventory, such as `fonts`, `ai`, `gui`, `flatpak`, `libvirt`, and `btrfs`.
  - `pinned_install` was ported early, on 2026-12-20, so the `btrfs` role could install grub-btrfs from a pinned release; it has no other caller yet. The port dropped `format: file` and its `file` field, which only M+ 1 Code used.
  - When porting `fonts`, take M+ 1 Code from Nerd Fonts' `MPlus.tar.xz` release, which includes `M_Plus_1_code`, as an ordinary `tar` entry. Check the archive's layout first, and change Kitty's `font_family` to the patched font's name, "M+1Code Nerd Font".
- [ ] For each role, decide what the coding agent's users need beside `sean`: tools that every user shares, in `/usr/local`, and tools each user installs for itself, such as the agents that update themselves.
- [ ] Packages the overlay roles left to the image become package tasks again under the install rules, where Fedora packages them.
- [ ] Each ported role's README and MONITORING describe it on standard Fedora.

## 5. Reinstall x1carbon18

Done early, before the VM test loop, by hand from Fedora 45's KDE ISO (`Fedora-KDE-Desktop-Live-45-1.4.x86_64.iso`), following [SysGuides' guide](https://sysguides.com/fedora-44-with-btrfs-snapshot-and-rollback-support). Its install shows what the KDE ISO's installer produces, which step 8's kickstarts reproduce with the Everything netinst rather than by installing the KDE ISO's image with `liveimg` from a second ISO.

- [ ] Back up what lives only on x1carbon18, above all `/srv/s`: its btrbk snapshots are on the same disk. Record its current state with `homelab-vm-spike/collect-host-facts.sh`.
- [x] Installed 2026-12-12 by hand from the KDE ISO with SysGuides' full-disk encryption guide: LUKS2, `/boot` inside the encrypted btrfs root, and the guide's subvolumes, with `gdm` where KDE needs `plasmalogin`, replaced by a `plasmalogin` subvolume on 2026-12-19. TPM2-enrolled, with Secure Boot on.
- [x] Recorded its state with `collect-host-facts.sh` right after the first boot, keeping `/root/anaconda-ks.cfg`: `homelab-vm-spike/output/facts-x1carbon18-fresh.txt`, 2026-12-12.
- [x] Decided 2026-12-19: x1carbon18 is installed by hand and not from a kickstart. The kickstart pilot moves to the first desktop in step 7.
- [ ] Decided 2026-12-20: reinstall x1carbon18 without encryption, with Secure Boot on, following [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md) rather than SysGuides' full-disk encryption guide and post-install script.
- [ ] Run the root `x1carbon18.yml`, from before the spike; it gains the spike's improvements as step 4 ports them.
- [ ] Run the capability tests and the hardware checks on the laptop.

## 6. Remove the spike

- [ ] Fold any remaining keepers from `immutable/` into the root.
- [ ] Delete `immutable/`, imgman included, and what refers to it: the `test-bootc-image` skill, settings, and mentions in the root `README.md`, `AGENTS.md`, and elsewhere.
- [ ] Check that `docs/bootc-spike-2026.md` links only to commits that still hold what was deleted.
- [ ] Delete published images from github

## 7. Reinstall the desktops with Fedora 45

desktop22 and desktop25 move from Fedora 44 to 45 by reinstalling, not upgrading, from the same kickstarts as their VMs, before Fedora 44's end of life on 2027-06-02. A fresh install drops what years of desktop changes left behind: `imsettings` and `setroubleshoot-server`, behind some of desktop25's boot errors, are in neither Fedora's KDE image nor the KDE kickstart.

- [ ] Decide what of step 8's work carries over to real hosts: the kickstarts, and how the values that differ between a VM and its host are supplied, such as the system disk by its ID, the hostname without `-vm`, and the real login.
- [ ] Decide how a kickstart reaches the hardware, proven on the first desktop reinstalled: a USB stick or SD card labeled `OEMDRV` beside the stock netinst USB, which Anaconda reads `ks.cfg` from automatically; an ISO with the kickstart inside, built by `mkksiso` from the `lorax` package; or a web server, which odroidh3plus could not use for its own reinstall.
- [ ] desktop25 gains its second NVIDIA card. Without Secure Boot, RPM Fusion's NVIDIA driver needs no module signing.
- [ ] Fix the failing network mounts, the most of desktop25's boot errors, which come from the `network_storage` role and return after any reinstall.
- [ ] For each desktop: back up what lives only on it, test its kickstart in its VM, reinstall it, run its playbook, then the capability tests and the hardware checks.

## 8. Workflow, part 1: the VM test loop

A new Python script, designed from scratch with imgman's lessons, replaces imgman. It installs VMs from kickstarts with `virt-install` and manages them through libvirt; [`workflow-improvements-plan.md`](workflow-improvements-plan.md) records why, and the decisions on the ISO, names, encryption, and Secure Boot. The script is built in two passes, so odroidh3plus's upgrade waits only for what it needs: Fedora 43 has had no security fixes since 2026-12-02, and odroidh3plus runs the network services.

### 8a. Decide the rest of the stack

- [ ] How the playbook reaches a VM: copy the working tree in and run `ansible-playbook` inside it, as ansible-pull runs on the hosts, or run `ansible-playbook` from the workstation over SSH.
- [ ] The idempotence check: read the second run's change count from Ansible's JSON output rather than scraping the recap.
- [ ] Capability tests: pytest-testinfra, which Fedora packages and which is Python like the script, goss, or plain SSH checks like the VM spike's `check.sh`.
- [ ] Snapshot names and policy, such as `fresh-install` and `playbook-applied`. Testing reverts to a named snapshot first, unless told not to, so a test never passes because of something an earlier session left in the VM that the real host lacks.
- [ ] Settle any choice that is not obvious with a short spike, as the VM spike settled `virt-install` against Packer.
- [ ] Close the VM spike: move the findings in `homelab-vm-spike/README.md` into this plan and the workflow plan, keep its kickstarts and `collect-host-facts.sh` as starting material for the script, and delete the directory.

### 8b. The script, first pass

- [ ] Design its commands in a short design document before writing code. imgman's command structure, checks, and exit codes are the starting point to argue with, not to copy.
- [ ] Standard Fedora kickstarts for every host, odroidh3plus included, with the same user and the same disk layout as the real machine, and data disks that stand in for real ones where a host has them. Each desktop a host can run gets its own kickstart.
  - Kickstarts are named for their host and desktop, such as `x1carbon18-kde.ks`; VMs, and their hostnames, add `-vm`.
  - The KDE kickstarts reproduce an install from Fedora 45's KDE ISO with the netinst, with the package set the workflow plan lists, checked against x1carbon18's packages, enabled units, and failed units. The kickstart the KDE ISO's installer wrote is no template: a live install copies its image, so it has no `%packages`, and the Web UI's storage editor builds the layout itself, so it has only `mount` lines and a wrong timezone.
  - Set up by hand on every host, outside any role, and to be reproduced by the kickstart: the nested home subvolumes, which [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md) lists. Since 2026-12-20 the `btrfs` role sets up Snapper's `root` configuration and grub-btrfs, and Fedora 45's installer adds the fstab compression option. SysGuides' dnf snapshot hooks, on odroidh3plus only, are not reproduced: the snapshots around `ansible-pull.service` and `dnf5-automatic.service` replace them.
- [ ] The first commands:
  - install a host's VM from its kickstart;
  - take, list, and revert to named snapshots of it. The VM keeps its state between sessions, so work in it can continue across days, unlike imgman's overlays, which discarded every change when the VM stopped;
  - open a shell in it, or run a command;
  - apply the host's playbook in it.

### 8c. Upgrade odroidh3plus

- [ ] Build odroidh3plus-vm with the script, with its playbook applied and what odroidh3plus has by hand: Snapper's `root` configuration, grub-btrfs, and SysGuides' dnf hooks. Without them, the rehearsal tests a different system from the host.
- [x] Upgrade from Fedora 43 to 44: done by 2026-12-22, on odroidh3plus directly, without a rehearsal.
- [ ] Rehearse the upgrade from Fedora 44 to 45, which is supported until 2027-12-08.
- [ ] Rehearse rolling back a failed upgrade: restoring the whole snapshot subvolume, which is untested, and `snapper undochange`. `undochange`, SysGuides' way to undo a dnf transaction, restores files without their SELinux labels: in the VM spike, undoing an update that included systemd left `/usr/lib/systemd/systemd` labeled `lib_t` rather than `init_exec_t`, and the VM froze at boot until booted permissive. Every rollback procedure relabels afterward.
- [ ] Document the upgrade and rollback routines, then upgrade odroidh3plus to Fedora 45.

### 8d. The script, second pass

- [ ] Copy the working tree in and run the host's playbook twice, expecting no changes on the second run.
- [ ] Capability tests, starting from the spike's Phase 4 list: Neovim attaches `ts_ls` in a TypeScript project, a login shell starts without errors, rootless Podman runs a container, and names resolve through NextDNS. Add per-host checks as roles need them.
- [ ] A baseline: each host's current playbook and the capability tests, run in its VM, recorded before any role changes.
- [ ] A skill for the script, replacing `test-bootc-image`, for both agents.

## 9. Workflow, part 2

- [x] CI: a non-goal, decided 2026-12-11; [`workflow-improvements-plan.md`](workflow-improvements-plan.md) explains why.
- [ ] Rehearsed updates: the VMs stage and apply each update first, from their baseline snapshots, and run the capability tests, before the hosts' schedules stage it.
- [ ] A VM of odroidh3plus for agent tasks on the server, such as standing up GitLab from its Omnibus container image.
