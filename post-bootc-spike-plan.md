# Post-bootc-spike plan

## Current state (2027-01-01)

- **Temporary cleanup tasks:** desktop22, x1carbon18, and odroidh3plus still have the `pre_tasks` from step 12 that remove the old `logrotate` rule. Delete them from each playbook once that host has run it. They are done and deleted on desktop25, and so are all earlier ones on every host.
- **Steps 1 to 6 and 7a are done,** except for one open question in step 3, about what stages updates on a desktop other than Plasma. Step 7a replaced the network shares, which locked up systemd and KDE away from the LAN: the org files sync with Syncthing on every host and the phone, `/source` is no longer mounted, and `/srv/tier1` and `/srv/tier2` are mounted only on request. They are now under `/srv/nfs`.
- **Step 11 is done:** coding agents run as their own user, `dev-bot3246`, on the three workstations. Its plan is archived: [`agent-user.md`](docs/.archive/agent-user.md).
- **Step 12 is done:** `h t 2`, called `h a 2` since the capability tests took `h t`, runs the playbook twice, and every run has a log and a report. The first nightly runs on the other hosts are still to be checked.
- **Next:** the rest of the workflow work, steps 8 and 9, which 7b's reinstalls of the desktops build on. Step 10, Wayscriber, depends on none of it and can be done at any time.
- **Kitty on desktop25** is still 0.51.1 from the removed Hyprland COPR. Fedora 44 has 0.47.1, so it gets no updates until Fedora's is newer or `sudo dnf distro-sync 'kitty*'` downgrades it. desktop22 may be the same.
- **The VM-centric workflow plan is archived,** decided 2027-01-01: [`vm-centric-workflow.md`](docs/.archive/vm-centric-workflow.md). Changes are still written in `/opt/homelab-automation`. What was worth keeping moved to steps 8e and 8f.
- **The RHEL lab's move to `kslauncher`** has its own plan, `kslauncher-migration-plan.md` in the SCC-IT-230 repository. Its last step removes `start-latest-snapshot` from the `libvirt` role here.

## Decision

The homelab stays on standard Fedora, with ansible-pull and this repository's roles. The bootc spike, which was under `immutable/`, got x1carbon18 running from a bootc image with every role ported except `network_storage`. That experience showed the cost of an image-based OS for workstations whose software changes often: every program costs either deliberation, to keep it out of the image, or an image rebuild, VM tests, a download, and a reboot of every host, to put it in. The appendix of [`docs/bootc-spike-2026.md`](docs/bootc-spike-2026.md) has the full assessment.

The spike's final state, with imgman, the images, the kickstarts, the overlay roles, and the migration plan, is commit [`dd6fba5`](https://github.com/seantwie03/homelab-automation/commit/dd6fba5a6ea864a85a10af90ba53fdeb99fd3062) (2026-12-10). Everything under `immutable/` was removed on 2026-12-29, but stays readable in that commit.

## Goals

- Document the spike thoroughly, so that a redo in a couple of years starts from what was learned rather than from zero.
- Bring the spike's improvements into the root roles. What a coding agent's own user would need is deferred to step 11.
- Keep the workflows the spike introduced: a VM for every host to test changes in, and capability tests.
- Install each host from the same kickstart as its VM: the desktops are reinstalled from theirs when they move to Fedora 45, so each VM matches its host exactly.
- Leave no spike code in the repository.

## Order

Coding agents, step 11, were to come at the very end, decided 2026-12-29. Changed 2026-12-30: they come before the rest of the workflow work. The VM test loop and the rest of the workflow work, steps 8 and 9, come last, decided 2026-12-22: the edge cases of VMs that stand in for real hosts, such as a VM that shares its host's hostname and could reach the real tailnet, cost more for now than the VMs save. Changed 2026-12-28: role changes are tested in the VMs first, then run on x1carbon18. x1carbon18 was reinstalled by hand from Fedora 45's KDE ISO (step 5). `immutable/` is deleted once its role improvements are ported. The desktops' reinstall with Fedora 45 must finish before Fedora 44's end of life on 2027-06-02; if step 8's kickstarts are not ready by then, the desktops are reinstalled by hand, as x1carbon18 was. odroidh3plus was upgraded from Fedora 43 to 44 by 2026-12-22, without a rehearsal; its upgrade to 45, in step 8, has no rush, and must finish before Fedora 44's end of life on 2027-06-02.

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
  - The project: a development tool whose version differs between projects, such as Node.js, Python, or .NET, goes through mise, declared in the project's `mise.toml`. Rust is an exception since 2026-12-29: it comes from Fedora's packages until a project needs a toolchain of its own.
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

odroidh3plus keeps weekly updates from `dnf5-automatic`, applied live, with automatic reboots. The workstations stage updates and install them during the next reboot, before the desktop starts, so the running system never changes underneath you, as it did when a live NVIDIA driver update broke the session before a class. Decided 2026-12-22: Plasma Discover stages them through PackageKit's offline updates, rather than a timer of the role's own around `dnf5 upgrade --offline`, which would have rebuilt what Discover already does: staging, re-staging, and the restart dialog's choice to install or skip.

- [x] `dnf5-automatic` moved out of the `dnf` role into a `dnf_automatic` role, listed only in `odroidh3plus.yml`; `dnf` keeps the metadata refresh on every host. desktop25's `dnf5-plugin-automatic` was removed 2026-12-22. 2026-12-23.
- [x] desktop22 and x1carbon18: their playbooks' `tasks:` sections remove `dnf5-plugin-automatic`, its configuration and overrides, and, on desktop22, `imsettings`, whose daemon fails at every login. Once each host has run them and has Discover's settings from `docs/guides/kde/kde.org`, delete its `tasks:` section. desktop22's ran and was deleted 2026-12-23; x1carbon18's remains.
- [x] Discover's settings, applied by hand from `docs/guides/kde/kde.org`: Update software: Automatically; Update frequency: Daily; Apply system updates: After rebooting; and the Updates Are Available and Restart is Required pop-ups off. 2026-12-22.
  - "Update frequency" and "Notification frequency" are one setting, `RequiredNotificationInterval` in `~/.config/PlasmaDiscoverUpdates`, labeled by the update mode; Never (`-1`) stops automatic updates altogether. Discover's notifier starts a run when automatic updates are on, the network is online and not metered, updates are available, the session has been idle for a minute, Discover's window is closed, three hours have passed since the last run, and the frequency has passed since `LastUnattendedTrigger`, which it sets when a run starts (Discover 6.8's `notifier/UnattendedUpdates.cpp` and `DiscoverNotifier.cpp`).
  - Daily, not monthly: any package change, such as a `dnf install` or a package task in ansible-pull, cancels a staged update, and nothing re-stages it before the next run is due. With Monthly, an update cancelled on day 3 would wait for day 31. With staged updates, how often a host reboots sets how often it takes updates.
  - Discover stages only from a logged-in Plasma session, and updates Flatpaks too.
- [x] Verified on desktop25, 2026-12-23: after the night's sleep, Discover staged 133 packages at 06:04 within a minute of waking, updated the Flatpaks live, and a reboot installed the 121 updates in two minutes, with a successful result and no failed units. Its background run left a "13 of 14 items" progress pop-up that never cleared, after a `Job cancelled` in its Flatpak listing; watch whether it recurs. ansible-pull's catch-up run on waking finished before Discover's run started, and a staging run changes nothing on `root` but the two staging files at its end.
- [x] Check that the restart dialog offers a restart without installing a staged update. Untested: desktop25 had Session's Ask for confirmation off.
- [x] Snapshots: tested 2026-12-22 in a Fedora 44 KDE VM with this repository's subvolumes, `ansible-pull.service`'s snapshot wrap, and 889 updates staged with `pkcon update --only-download` and `pkcon offline-trigger`, as Discover stages them, with each rollback done by Btrfs Assistant's restore. ansible-pull's pre and post snapshots are the restore points; no snapshot is taken around the offline update itself.
  - The staged state is all on the `root` subvolume, so snapshots capture it: `/system-update`, which points to `/var/lib/PackageKit/prepared-update`, and `/var/lib/PackageKit/offline-update-action`. The downloaded packages are in `/var/cache/PackageKit`, outside the snapshots, and PackageKit deletes them after a successful update.
  - Restoring a snapshot taken before staging returns the old system with nothing staged, with no failed units.
  - Restoring a snapshot taken while an update was staged, as every nightly ansible-pull run is until the next reboot, stages it again: the next boot reinstalled all 909 packages, downloading them again, and ended on the updated system. Deleting `system-update` from the restored subvolume before rebooting returned the old system; the btrfs role's README lists the step.
  - A package installed while an update is staged cancels it, deleting `/system-update` and `prepared-update` but keeping the downloads. Restoring the snapshot from before that install staged the update again too.
  - A snapshot taken when the offline update starts would carry the staged state as well, so it would not remove the step.
  - Every offline update that upgraded libdnf5 reported failure (`failed-initialization`, `Cannot load libdnf plugin enabled from: /etc/dnf/libdnf5-plugins/00-systemd-inhibit.conf`) although every package installed and `dnf5 check` passed, so Discover's Failed Offline Update notification can be a false alarm.
  - Not tested: booting a staged snapshot read-only from grub-btrfs's menu, where `/system-update` would presumably start the update inside the RAM overlay.
- [x] A staged update made ansible-pull treat a desktop as a server, found 2026-12-29: while `/system-update` exists, `systemctl get-default` reports `system-update.target`, so `core` set `is_graphical_system` to false and every graphical-only task was skipped, on desktop25 on 2026-12-26 and 2026-12-29. `core` now reads the `default.target` links instead.
- [x] With two ansible-pull snapshots a night and `NUMBER_LIMIT=35`, the snapshots reach back about 17 days. Decide whether that is enough.
- [x] Decide whether Google Chrome, which comes from Google's DNF repository, needs updates between reboots.
- [ ] Before a workstation moves to a desktop other than Plasma, such as Noctalia with Umbriel, decide what stages its updates. Discover's notifier stages them only from a Plasma session, so without one nothing is staged and nothing installs. The `dnf_automatic` role would bring back live updates. Staging at reboot without Plasma would need a timer of its own, around `pkcon update --only-download` and `pkcon offline-trigger`, which is how the VM test staged updates, or around `dnf5 upgrade --offline`. The snapshot findings above hold either way, since both leave `/system-update` on `root`.

## 4. Port the role improvements

Done 2026-12-29.

One role at a time, first in the VM of a host that uses the role, then on x1carbon18 where the role applies to it: port the role, run the host's playbook twice, with `vms/vm-test.py apply --check-idempotence` in the VM and `h test` on the host, expecting no changes on the second run, and inspect the host over a shell. Then the role reaches `main`.

### Role checklist

Ordered from safest and most self-contained to highest touch, accounting for all 19 roles under `immutable/roles/` plus the two root roles affected by removals or merges (`devops` and `emacs`).

#### Done or bootc-only

- [x] `system/pinned_install` (2026-12-20): ported early so `btrfs` could install `grub-btrfs` from a pinned release. Dropped `format: file` and its `file` field, which only M+ 1 Code used, and added `pinned_install_changed_tools` and package prerequisites.
- [x] `system/btrfs` (2026-12-20): ported monthly scrub, `fstrim.timer`, disabling balance and trim timers, and `0700` plus SELinux relabeling on `.btrbk_snapshots`, alongside Snapper and pinned `grub-btrfs`. Remaining overlay diffs (`/var/home` subvolume paths and first-writable-mount scrub) are bootc-specific.
- [x] `runtimes/mise` (2026-12-24): ported shims-only (`/etc/profile.d/mise.sh` and `/usr/local/lib/environment.d/60-mise.conf`) with `auto_install = false` and no shell auto-activation (`mise activate` / `[env] _.python.venv`), and extended `tasks/install.yml` with `mise_conf_name` and `mise_tools`.
- [x] `runtimes/python` (2026-12-24): ported global `uv`, `ruff`, and `ty` pinned in `/etc/mise/conf.d/python.toml` via `mise`'s `install` entry point, removing the Fedora packages so standalone PEP 723 scripts work in any directory without a `mise.toml`, while inside a Python project commands use project-pinned versions through `uv run ...` or `mise run ...`.
- [x] `system/nextdns`: identical to the overlay role; nothing to port.
- [x] `runtimes/podman`: overlay only drops the `podman` package install; nothing to port.
- [x] `system/tailscale`: overlay only drops the repo cleanup and package install (optional README variable-table refresh only).

#### Tier 1: safest / quick wins

- [x] `system/core` (2026-12-26): added the task keeping `/home/{{ user }}` at mode `0700` owned by `{{ user }}`, while keeping all existing RPM package tasks.
- [x] `apps/onepassword` (2026-12-26): tightened `~/.config/autostart` from `0755` to `0700` (and matched the mode in `apps/gui` and `apps/gaming` so the three roles stay idempotent). Kept all RPM repo, signing key, and package tasks.
- [x] `runtimes/flatpak` (2026-12-26): added `tasks/install.yml` (`flatpak_apps`, `method: system`, `remote: flathub`), added `meta/argument_specs.yml`, set explicit `method: system` on `flatpak_remote`, and switched Flatseal to include `install.yml`, keeping the `flatpak` RPM install task.

#### Tier 2: moderate risk (mise migrations and self-contained rewrites)

- [x] `apps/ai` (written 2026-12-28, run on the hosts 2026-12-29): replaced by a role for each agent, instead of porting the spike's role. Its loop of vendor installers was too complicated, and piping scripts into a shell is not wanted.
  - `claude_code` (with the ACP adapter), `antigravity`, `codex`, and `opencode` each install their latest GitHub release for every user through `pinned_install`'s new `latest_install` entry point, so `ansible-pull` updates them. The old entry point is now `versioned_install`.
  - The playbooks list only `claude_code` and `antigravity`. `ai_health_monitor` includes `codex`'s `install` entry point. No host uses `opencode`.
  - `align-tables` moved to `emacs`.
  - Each playbook's `tasks:` section, which removed the old npm packages and the copies in the home directory, was deleted 2026-12-29.
  - x1carbon18 gains `ai_health_monitor`. Its steering reserves Attention Required for non-functional backups, or a host that will not boot or will break within 3 days; other problems get a new Follow-up verdict.
  - `apps/cli` and `apps/emacs` set `~/.config`, `~/bin`, `~/.config/emacs`, and `~/.local/share/applications` to `0700`, so the roles do not undo each other's modes. That finishes `apps/emacs`'s item below.
- [x] `apps/cli` (safe partial, written 2026-12-28, run on the hosts 2026-12-29): `agg`, `pyroclear` (from the `seantwie03/pyroclear` fork, configured for kitty-demo with a random effect), `resvg`, and `yazi` come from `versioned_install`, and the role no longer depends on `rust`.
  - It installs `gcc` itself, for tree-sitter parsers, and the Fedora packages Yazi uses.
  - Not ported: `~/.config/environment.d/50-local-bin.conf`, since Plasma's session already has `~/.local/bin` on `PATH`, and the longer `updatedb.j2`, since the lists stay in `defaults/main.yml`.
  - Each playbook's `tasks:` section, which removed the old installs, was deleted 2026-12-29.
- [x] `runtimes/dotnet` (2026-12-29, run on the hosts the same day): removed instead of moved to mise. Its only use was Mason's Roslyn language server, for C# in Neovim and Emacs, and no C# is written on these hosts. A project that needs .NET pins the SDK in its own `mise.toml`.
  - Neovim and Emacs lose their Roslyn configuration. Emacs keeps `csharp-ts-mode`, which needs only the tree-sitter parser.
  - Each playbook's `tasks:` section removes the packages, Mason's Roslyn, and the SDK's files in the home directory. It was deleted 2026-12-29.
- [x] `apps/fonts` (2026-12-29, run on the hosts the same day): Google Fonts, the Adobe git clones, and the seven Nerd Fonts replaced by `versioned_install` for Iosevka Curly, Iosevka SS12, and Symbols Nerd Font, the only Nerd Font, plus Fedora packages for Noto and for fonts web pages name.
  - Decided 2026-12-29: no M+ 1 Code or Ubuntu Mono, since Iosevka SS12 has Ubuntu Mono's style, and no Microsoft fonts, since their installer downloads from SourceForge.
  - The Google Fonts copy made `sans-serif`, `serif`, and `monospace` resolve to Arabic Noto fonts.
  - Waybar, Wofi, and Fuzzel name Noto Sans and Symbols Nerd Font, and Ghostty and Neovim's GUI font Iosevka Curly. The Waybar, Wofi, Fuzzel, and Ghostty changes are untested.
  - Each playbook's `tasks:` section deletes the old fonts. It was deleted 2026-12-29.
- [x] `runtimes/rust` (2026-12-29, run on the hosts the same day): stays on Fedora's packages instead of moving to mise, and adds `rustfmt` and `gcc`. No role needs Rust any more; it is for compiling Rust projects and for `rust-analyzer` in Emacs and Neovim.
  - desktop22 and desktop25 gain the role, which x1carbon18 already had.
  - Fedora's `cargo` ignores `rust-toolchain.toml`. If projects that need their own toolchain become common, install Rust with mise instead, through the `mise` role's `install` entry point.
- [x] `runtimes/nodejs` (2026-12-29, run on the hosts the same day): Node.js, pnpm, and Bun come from mise, through its `install` entry point, instead of the NodeSource RPM and global `npm`.
  - The versions stay the ones the hosts already ran: Node.js 24.24.0, pnpm 11.18.0, and Bun 1.3.14. The SCC-IT-230 repository requires that pnpm version and Node.js 24.
  - Each playbook's `tasks:` section removes the RPM, the repository, its signing key, and the global packages. It was deleted 2026-12-29.

#### Tier 3: higher touch / Install Rules decisions

- [x] `runtimes/libvirt` (2026-12-29, run on the hosts the same day): the role defines the `default` and `isos` storage pools, uses the modular daemons' sockets instead of `libvirtd`, and keeps Fedora's packages, `virt-manager` included, since Fedora packages beat Flatpak and `kslauncher` uses the host's libvirt directly.
  - Decided 2026-12-29: `libvirt_windows_guests`, `false` by default, controls the unsigned `virtio-win` repository and its drivers, since no host has a Windows VM. `false` removes both. The repository is now `stable` instead of `latest`.
  - Each playbook's `tasks:` section disables `libvirtd` and removes the old repository. It was deleted 2026-12-29.
- [x] `apps/cli` (remaining decisions, 2026-12-29): `gh`, `neovim`, `tree-sitter`, `asciinema`, and `pandoc` stay Fedora packages, and `apps/emacs` stays a separate role, since `gui` and `orbit` depend on it.
  - If a Fedora update to Neovim, `tree-sitter`, or `asciinema` ever breaks something, move that program to `versioned_install`, to control its upgrades and rollbacks.
  - The unused `presenterm` tasks are deleted. Its dotfiles stay.
- [x] `apps/gui` (2026-12-29, run on the hosts the same day): Kitty, Inkscape, and qBittorrent stay Fedora packages, and Chrome, Zoom, Solaar, and printing stay as they are. Haruna replaces mpv, and Skanpage replaces Simple Scan, both from Fedora. mpv's dotfiles stay.
  - The role no longer installs VS Code, VS Code Insiders, JetBrains Toolbox, or tldraw. Hosts that have them keep them.
  - The `tasks:` sections of desktop22 and desktop25 remove Hyprland and its COPR, which also supplied desktop25's Kitty. They were deleted 2026-12-29.
  - Wayscriber moved into this role from `wm/screen_annotation`, which is deleted. Section 10 has the rest of its work.
- [x] Unused `niri` setup (written 2026-12-29; run on every workstation the same day): the `tasks:` sections of the three workstations remove `niri`, Waybar, and the programs around them. The `wm` roles and their dotfiles stay. Delete the sections once each host has run them.
  - Every playbook's section also makes `/usr/bin/python3` writable only by root again. `ansible_pull`'s permissions task followed symlinks out of the repository; it now skips them.

#### Optional hygiene and root-only cleanup

- [x] `system/ansible_pull` (hygiene only, 2026-12-29, run on x1carbon18 the same day; the task that sets the repository's permissions was fixed 2026-12-29 too): `0644 root:root` on `h_completion.bash`, `mapfile` ShellCheck cleanup in `h_completion.bash.j2`, and separate `daemon_reload` + `service` tasks per `AGENTS.md`. Leave pip, Snapper, `dnf-makecache`, and `/opt/homelab-automation` intact for standard Fedora.
- [x] `apps/devops` (written 2026-12-29; run on every workstation the same day): the role is deleted. Decided 2026-12-29:
  - ShellCheck stays available to every user, for one-off scripts, as a Fedora package in `apps/cli`. It releases rarely, and projects seldom need different versions.
  - A project that needs Terraform or the AWS CLI pins it in its own `mise.toml`. `mise x aws-cli -- aws` runs one without adding it to any configuration.
  - Vagrant is dropped, since `kslauncher` creates the VMs, and so is `bcvk`, which only boots bootc images.
  - The `tasks:` sections of the three workstations remove the packages, the HashiCorp repository and key, and the AWS CLI. Vagrant's boxes and settings in a user's `~/.vagrant.d` stay.
- [x] `apps/emacs` (2026-12-28, with the agent roles): tighten `~/.config`, `~/.config/emacs`, and `~/.local/share/applications` modes from `0755` to `0700`.

### Per-role porting criteria

- [x] Packages the overlay roles left to the image become package tasks again under the install rules, where Fedora packages them. Checked 2026-12-29 against every script in `immutable/images/scripts`.
- [x] Each ported role's README and MONITORING describe it on standard Fedora. Checked 2026-12-29, with most of the MONITORING checks that need no root run on x1carbon18. The coding agent's users, once a criterion here, moved to step 11.

## 5. Reinstall x1carbon18

Done early, before the VM test loop, by hand from Fedora 45's KDE ISO (`Fedora-KDE-Desktop-Live-45-1.4.x86_64.iso`), following [SysGuides' guide](https://sysguides.com/fedora-44-with-btrfs-snapshot-and-rollback-support). Its install shows what the KDE ISO's installer produces, which step 8's kickstarts reproduce with the Everything netinst rather than by installing the KDE ISO's image with `liveimg` from a second ISO.

- [x] Back up what lives only on x1carbon18, above all `/srv/s`: its btrbk snapshots are on the same disk. Record its current state with `homelab-vm-spike/collect-host-facts.sh`.
- [x] Installed 2026-12-12 by hand from the KDE ISO with SysGuides' full-disk encryption guide: LUKS2, `/boot` inside the encrypted btrfs root, and the guide's subvolumes, with `gdm` where KDE needs `plasmalogin`, replaced by a `plasmalogin` subvolume on 2026-12-19. TPM2-enrolled, with Secure Boot on.
- [x] Recorded its state with `collect-host-facts.sh` right after the first boot, keeping `/root/anaconda-ks.cfg`: `homelab-vm-spike/output/facts-x1carbon18-fresh.txt`, 2026-12-12.
- [x] Decided 2026-12-19: x1carbon18 is installed by hand and not from a kickstart. The kickstart pilot moves to the first desktop in step 7.
- [x] Decided 2026-12-20: reinstall x1carbon18 without encryption, with Secure Boot on, following [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md) rather than SysGuides' full-disk encryption guide and post-install script.
- [x] Run the root `x1carbon18.yml`, from before the spike; it gains the spike's improvements as step 4 ports them.
- [x] Run the capability tests and the hardware checks on the laptop.

## 6. Remove the spike

- [x] Fold any remaining keepers from `immutable/` into the root. Done 2026-12-29: restoring a file from a btrbk snapshot, in the `btrfs` README; copy-on-write turned off for VM disks, now set by the `libvirt` role; and the hardware checks, in step 7b.
- [x] Delete `immutable/`, imgman included, and what refers to it: the `test-bootc-image` skill, settings, and mentions in the root `README.md`, `AGENTS.md`, and elsewhere. Done 2026-12-29. Paths under `immutable/` in this plan are readable at the [`bootc-spike-2026`](https://github.com/seantwie03/homelab-automation/tree/bootc-spike-2026) tag.
- [x] Check that `docs/bootc-spike-2026.md` links only to commits that still hold what was deleted. Checked 2026-12-29: every link into the repository exists at its tag.
- [x] Delete published images from github. Done 2026-12-29: the package `ghcr.io/seantwie03/workstation-kde`.

## 7. Replace the network shares, then reinstall the desktops with Fedora 45

### 7a. Replace the network shares

Added 2026-12-29. It comes before the reinstalls, so they never set up the old mounts. The `network_storage` role mounts `/srv/tier1`, `/srv/tier2`, and `/source` from odroidh3plus over NFS, and bound `/srv/tier1/docs` to `~/u` until the org files moved. Away from the LAN, the mounts lock up KDE until a reboot. They also cause most of desktop25's boot errors. desktop22 and desktop25 kept the role; x1carbon18 did not have it, so it had no org files, until 2026-12-29, when the role was added there with the shares mounted only on request.

The cause of the lockups, reproduced in `x1carbon18-kde-vm` on 2026-12-29: the automounted bind mount of `/srv/tier1/docs` on `~/u`. When something touched `~/u` while `/srv/tier1` was mounted and the server was unreachable, systemd's main process checked the bind mount's source itself and froze, since NFS's default, `hard`, waits without limit. `systemctl` and new logins then hung until the server was back. The NFS automounts alone did not freeze systemd, only programs that touched the shares.

The direction, by kind of data:

- **Source code:** git clones in `~/s` on each workstation, instead of the `/source` share.
- **Org files:** in `~/u`, synced with Syncthing to every workstation and the phone, so each has a local copy that works offline.
- **Sensitive documents:** only on odroidh3plus, in the rest of `/srv/tier1/docs`, and never copied to other devices. They no longer use `~/u`.

Source code:

- [x] Decided 2026-12-29: stop mounting `/source` now, and move each project to `~/s` when it is next worked on. The data stays on odroidh3plus. A clone from there brings unpushed commits on branches, but not stashes, uncommitted changes, or ignored files, so check for those first.
- [x] Decided 2026-12-29: retiring `/source` is not part of this plan. Before its data is deleted, check it on odroidh3plus for repositories with uncommitted, unpushed, or stashed work, repositories with no remote, and files that are in no repository.
- Once the projects in use have moved to `~/s`, remove `/source` from the `nfs` role's exports. Keep the data on odroidh3plus until the clones have been in use for a while.

Org files:

- [x] Decided 2026-12-29: they go directly in `~/u`. There are five, none sensitive. On odroidh3plus, Syncthing shares `/srv/tier1/docs/org`, where they already are, so the desktops keep editing the same files over NFS until they move, and btrbk's snapshots of `/srv` keep old versions.
- [x] A `syncthing` role, which runs Fedora's package as `sean`'s user service, written and tested in the VM 2026-12-29. Every host has it.
  - A systemd sandbox hides everything but Syncthing's state and `syncthing_folders`, so the sensitive documents beside the org files on odroidh3plus cannot be shared by mistake. The role also refuses a folder on a network mount.
  - Decided 2026-12-29: no relays or global discovery. Devices sync on the LAN, or over Tailscale when it is on.
- [x] Done 2026-12-29, and edits sync both ways: run both hosts' playbooks, then pair them by hand and share only `/srv/tier1/docs/org`, as the role's README describes, with a password on each web interface. Its parent, `/srv/tier1/docs`, holds the sensitive documents and must never be shared.
- [x] Done 2026-12-29: pair the phone, as the `syncthing` role's README describes. The phone runs Android and already uses Bloom for org files.
  - Uses [BasicSync](https://github.com/chenxiaolong/BasicSync), through Obtainium, with the `arm64-v8a` APK. Verify the first APK's signature, allow direct file access, and exempt it from battery optimization. Point Bloom at the same folder.
  - Turn off relays, global discovery, and NAT traversal by hand, since no role configures the phone.
  - It syncs on the LAN, and over mobile data with Tailscale on, once BasicSync's "Require unmetered network" is unchecked. It uses NextDNS as its Private DNS, which cannot be on together with Tailscale, so expect it to sync mostly on the LAN.
- [x] Delete CIFS Document Provider from the phone, now that Syncthing works there. It is also how the phone reaches the other documents on `/srv/tier1`, over Samba, so decide first whether the phone still needs them.
- [x] Done on both desktops 2026-12-29: after the org files sync between odroidh3plus and x1carbon18, move the desktops. Not before: their timers apply a commit the same night, and Emacs would then start an empty inbox in the new `~/u`. In each desktop's playbook, add the temporary `pre_tasks` below, `bind_mounts: []` on `network_storage` so that it does not mount `~/u` again, and the `syncthing` role. The run replaces the mount with an empty directory and leaves the files on odroidh3plus alone; `/srv/tier1` stays mounted. Tested in the VM 2026-12-29, with a local directory in place of the NFS share.

  ```yaml
  # Delete this section once this host has run it.
  pre_tasks:
    - name: automount of ~/u is stopped
      ansible.builtin.systemd:
        name: home-{{ user }}-u.automount
        state: stopped
      register: u_automount
      failed_when:
        - u_automount is failed
        - "'Could not find the requested service' not in u_automount.msg | default('')"

    - name: ~/u is not a mount
      ansible.posix.mount:
        path: /home/{{ user }}/u
        state: absent

    - name: systemd forgets the mount of ~/u
      ansible.builtin.systemd:
        daemon_reload: true
      changed_when: false
  ```
- [x] Done 2026-12-29: on each desktop, close Emacs and anything else using `~/u` before that run, since a program with a file open there keeps using the old mount. Then pair the desktop in Syncthing's web interface, and delete its `pre_tasks`.
- [x] After both desktops have moved, set `org-directory` in `dotfiles/emacs/init.el` to `~/u`. Done 2026-12-29.

Sensitive documents:

- [x] Decided 2026-12-29: they stay on `/srv/tier1` over NFS, since they are rarely used. Known weakness: the `nfs` role's exports let any device on the LAN or the tailnet read and write the files as `sean`, without a password, and NFS sends them unencrypted on the LAN. The alternatives, if that matters later:
  - NFS exported only to the tailnet, which encrypts it and identifies each device.
  - SFTP, through `sshfs` or Dolphin, which is encrypted and uses the SSH keys in 1Password.
  - Samba, whose role already exists, with its password and encryption required.
- [x] The `network_storage` role mounts the shares only on request, with no automount, and with options that make an unreachable server return an error instead of waiting. Tested 2026-12-29 in `x1carbon18-kde-vm`, cut off from a stand-in NFS server. With nothing mounted, KDE and systemd were unaffected, and Dolphin listed the shares without mounting them. With a share left mounted, Plasma, KWin, and systemd still answered, but Dolphin and `df` froze, and requests failed only after 45 to 90 seconds, so unmount before leaving.
- [x] Decided 2026-12-29: leave the server's NFS exports and Samba shares as they are, open to any device on the LAN or the tailnet.

Then:

- [x] Decided 2026-12-29: the desktops keep `/srv/tier1` and `/srv/tier2`, mounted on request, since they are used rarely.
- [x] Done on desktop22 2026-12-29: run its playbook with the temporary `pre_tasks` that stop the automounts and remove `/source` from `/etc/fstab`, then delete them. Both shares mount and unmount without `sudo`.
- [x] The same on desktop25, done 2026-12-30: its playbook ran without failures, and its `pre_tasks` are deleted. No automounts are left, `/source` is gone, and both shares mount and unmount without `sudo`.
- [x] Done 2026-12-29: update steps 8 and 8d of this plan, which test the NFS mounts. `docs/emacs-kiro-multi-root-projects.md` stays as it is, since it is for the work machine, which still has its own `~/u`, and so does the Windows guide, which is no longer used.

### 7b. Reinstall the desktops

desktop22 and desktop25 move from Fedora 44 to 45 by reinstalling, not upgrading, from the same kickstarts as their VMs, before Fedora 44's end of life on 2027-06-02. A fresh install drops what years of desktop changes left behind: `imsettings` and `setroubleshoot-server`, behind some of desktop25's boot errors, are in neither Fedora's KDE image nor the KDE kickstart.

- [x] Decide what of step 8's work carries over to real hosts (2026-12-26): the same `.ks.j2` kickstart templates (`workstation-kde.ks.j2`, `odroidh3plus.ks.j2`) drive both VMs and bare metal without any `is_vm` flag, parameterized by real machine properties (`system_disk` relative to `/dev`, `srv_disks`, `host_name`, `user_password_hash`, plus `{% if vm.ip is defined and vm.ip %}` and `{% if vm.ssh_public_key is defined and vm.ssh_public_key %}`). Bare-metal kickstarts render with `kslauncher render <host> --fleet vms/hardware/kslauncher.toml`.
- [ ] Decide how a kickstart reaches the hardware, proven on the first desktop reinstalled: a USB stick or SD card labeled `OEMDRV` beside the stock netinst USB, which Anaconda reads `ks.cfg` from automatically; an ISO with the kickstart inside, built by `mkksiso` from the `lorax` package; or a web server, which odroidh3plus could not use for its own reinstall.
- [ ] Let the playbooks do more of the setup, agreed in outline 2026-12-30. The manual part of [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md) then ends before "Create the nested home subvolumes", and Ansible does the rest:
  - **`HOSTNAME.yml`, the normal playbook,** creates a nested home subvolume only where nothing exists yet, so it is safe every night. Where it finds an ordinary directory, it reports it and leaves it alone. The list can be a variable of the `btrfs` role, such as `btrfs_home_subvolumes`, beside `btrfs_subvolumes`, which lists `/srv/s` and `/srv/u`.
  - **`bootstrap_HOSTNAME.yml`, run once for each install,** converts directories that already have files in them. It moves, copies, and deletes, so it must not run unattended, or while `sean` is logged in to KDE.
  - Run both from a text console before the first login to KDE, so that few directories need converting. The bootstrap playbook goes first.
  - The `btrfs` role has to come before the roles that fill those directories, such as `cli` and `claude_code`. Check the order in each playbook.
  - `~/.ssh` needs mode 0700, and each new subvolume needs `restorecon`, as the guide's commands do now.
  - `workstation-kde.ks.j2` creates the same subvolumes in `%post`. The kickstarts will probably not be used for the reinstalls, but that is undecided as of 2026-12-30. If they are, decide whether this one still creates the subvolumes, so that the list is not kept in two places.
  - Later, perhaps combine `btrbk_volumes` and `btrfs_subvolumes`, which name the same subvolumes.
- [ ] desktop25 gains its second NVIDIA card. Without Secure Boot, RPM Fusion's NVIDIA driver needs no module signing.
- [ ] For each desktop: back up what lives only on it, test its kickstart in its VM, reinstall it, run its playbook, then the capability tests and the hardware checks.
- [ ] The hardware checks, from the spike's list for x1carbon18, plus what each desktop adds:
  - Audio: output switching, the microphone, and media keys work.
  - Zoom: audio, microphone, webcam, and screen sharing work.
  - Suspend and resume work, and the network reconnects.
  - External displays work on every port in use.
  - `vainfo`, or the NVIDIA equivalent, lists hardware video decoding.
  - `fwupdmgr get-updates` runs.
  - On the desktops, `nvidia-smi` reports each card, and Steam sees the library on the games disk.

## 8. Workflow, part 1: the VM test loop

Each homelab host (`x1carbon18`, `desktop22`, `desktop25`, `odroidh3plus`) gets a long-lived, scaled-down VM matching its OS, disk count, partitions/filesystems, and approximate patch level, used for playbook development, capability tests, and major-version upgrade rehearsals. Each VM's baseline moves forward with its host (taking updates on roughly the host's schedule and re-snapshotting `playbook-applied`) rather than rebuilding images from scratch.

`kslauncher` replaces imgman for VM creation, dedicated NAT networking, generated SSH keys/config, `known_hosts`, `discard=unmap` qcow2 disks, snapshots, console access, and teardown, with a thin homelab test runner in `vms/` handling repo sync, local playbook execution, and capability tests. Adoption begins once `kslauncher` Phase 2 lands (`boot = "uefi"` and `snap`).

### Design decisions

- **`virt-install` + kickstarts from the Everything netinst (2026-12-12):** Packer (BSL binary, HCL templates, boot-menu keystrokes, and reusable images that long-lived snapshotted VMs never reuse) and osbuild `image-builder` (no package-based desktop image type) were ruled out. Fedora's KDE live ISO cannot be automated via `inst.ks=`; the Everything netinst reproduces it (`@^kde-desktop-environment`, `@kde-desktop`, `@kde-apps`, `@kde-media`, `@kde-pim`, `@libreoffice`, `@desktop-accessibility`, `fedora-release-kde-desktop`, `kernel-modules-extra`, `nvme-cli`, `udisks2-btrfs`, excluding `digikam`, `k3b`, `krusader`, `ktorrent`, and `qemu-user-static`, and omitting installer, live-boot, LVM, Stratis, iSCSI, and Clevis packages).
- **No disk encryption (2026-12-12):** laptops stay suspended rather than powered off, credentials live off disk (such as SSH keys in 1Password), `/boot` stays inside the btrfs root so snapshots include kernels, and VMs boot unattended.
- **No Secure Boot on desktops (2026-12-12):** without disk encryption it adds little, and leaving it off spares desktop22 and desktop25 NVIDIA MOK/module signing. Turning it on later (e.g., for kernel anti-cheat such as Easy Anti-Cheat v2) is a firmware toggle plus signed driver work.
- **Names (2026-12-12, updated 2026-12-26):** libvirt domains and SSH aliases add `-vm` (`x1carbon18-kde-vm`, `odroidh3plus-retroarch-vm`), while guest OS hostnames stay the real host names (`x1carbon18`, `desktop22`, `desktop25`, `odroidh3plus`) so roles reading `ansible_facts['hostname']` (`kitty.yml`, `ansible_pull`, `h`) run unmodified.
- **Shared `.ks.j2` templates with no `is_vm` flag (2026-12-26):** one workstation template (`workstation-kde.ks.j2`) and one server template (`odroidh3plus.ks.j2`) serve both VMs and bare metal using real machine properties (`system_disk` relative to `/dev`, `srv_disks`, `host_name`, `user_password_hash`, `{% if vm.ip is defined and vm.ip %}`, and `{% if vm.ssh_public_key is defined and vm.ssh_public_key %}`). Bare-metal kickstarts render from the same templates with `kslauncher render <host> --fleet vms/hardware/kslauncher.toml`.
- **Local playbook execution + `ConditionVirtualization=no` (2026-12-26):** the runner syncs the working tree into `/opt/homelab-automation` and runs `ansible-playbook` inside the VM over SSH as `root` (with `kslauncher`'s generated key, keeping `rootpw --lock` and `sean`'s passworded `sudo` identical to bare metal). No role gets an `is_vm` branch; instead, one-time VM bootstrap writes `/etc/systemd/system/<unit>.service.d/99-skip-in-vm.conf` with `ConditionVirtualization=no` for `ansible-pull.service`, `dnf5-automatic.service`, and `ai-health-monitor.service`, so Ansible still manages their real units idempotently while systemd cleanly skips catch-up runs in VMs. The real NFS shares (`network_storage`) are not usable from a VM: odroidh3plus refused `x1carbon18-kde-vm`'s mount on 2026-12-29, probably because NAT gives its requests an unprivileged source port, so test against a stand-in NFS server; login-gated services like Tailscale stay unauthenticated.

### 8a. Remaining stack decisions

- [x] After `kslauncher` Phase 2, update `kslauncher inventory` to default `ansible_user` to `ssh_users[0]` when `ssh_users` is non-empty (falling back to `root`) (2026-12-26).
- [x] The idempotence check reads the second run's change count from Ansible's JSON output rather than scraping the recap (2026-12-27). Step 8e covers what it still lacks.
- [x] Capability tests: pytest, with tests inside each role, decided 2027-01-01. They have their own plan, [`capability-test-plan.md`](docs/.archive/capability-test-plan.md).
- [ ] Snapshot names and policy, such as `fresh-install`, `bootstrapped`, and `playbook-applied`. Testing reverts to a named snapshot first, unless told not to, so a test never passes because of something an earlier session left in the VM that the real host lacks.
- [ ] Close the VM spike: move any remaining findings in `homelab-vm-spike/README.md` into this plan, keep its kickstarts and `collect-host-facts.sh` as starting material for `vms/`, and delete the directory.

### 8b. `vms/` fleet config, kickstarts, and thin runner (first pass)

- [x] Wait for `kslauncher` Phase 2 (`boot = "uefi"` and `kslauncher snap`), and install `kslauncher` on the workstation (2026-12-27).
- [x] Create `vms/kslauncher.toml` (fleet `homelab`, dedicated NAT `[network]` `192.168.124.0/24` with static IPs, `boot = "uefi"`, `ssh_key = "generate"`, `ssh_config = true`) covering `x1carbon18-kde-vm`, `desktop22-kde-vm` (with a 10 GiB dummy games disk), `desktop25-kde-vm`, and `odroidh3plus-vm` (30 GiB system disk + two 10 GiB `/srv` RAID1 disks), plus `vms/hardware/kslauncher.toml` for bare-metal `kslauncher render` (2026-12-27).
- [x] Create shared Jinja2 kickstarts under `vms/kickstarts/` (`workstation-kde.ks.j2` and `odroidh3plus.ks.j2`), with no `is_vm` flag (2026-12-27):
  - Parameterized `system_disk` (relative to `/dev`, with a `%pre` block-device check before `clearpart`), `srv_disks`, `host_name`, `user_password_hash`, `fedora_version`, static IP vs DHCP (`{% if vm.ip is defined and vm.ip %}`), and SSH/sshd (`{% if vm.ssh_public_key is defined and vm.ssh_public_key %}`).
  - Reproduces Fedora 45's KDE ISO package set from the Everything netinst (listed under Design decisions above).
  - Creates the nested home subvolumes from [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md) in `%post` with `restorecon`, preserving any directory Anaconda already created (such as `~/.ssh`).
  - Validated all 8 rendered kickstarts (4 VM + 4 bare-metal) with `pykickstart`.
- [x] Build the thin runner in `vms/vm-test.py` (wrapping `kslauncher` + `ssh`/`rsync`) for first-pass operations (2026-12-27):
  - `bootstrap`: installs Ansible prerequisites from [`docs/fedora-install-snapper-support.md`](docs/fedora-install-snapper-support.md), writes the three `ConditionVirtualization=no` drop-ins, and takes an offline `bootstrapped` snapshot;
  - `sync` and `apply`: syncs the working tree into `/opt/homelab-automation`, applies the host's playbook locally inside the VM, and supports `--revert` and `--check-idempotence` (reading Ansible JSON callback output).

### 8c. Upgrade odroidh3plus

- [ ] Build `odroidh3plus-retroarch-vm` with `kslauncher`, with its playbook applied and what odroidh3plus has by hand (Snapper's `root` configuration, grub-btrfs, and SysGuides' dnf hooks). Without them, the rehearsal tests a different system from the host.
- [x] Upgrade from Fedora 43 to 44: done by 2026-12-22, on odroidh3plus directly, without a rehearsal.
- [ ] Rehearse the upgrade from Fedora 44 to 45, which is supported until 2027-12-08.
- [ ] Rehearse rolling back a failed upgrade: restoring the whole snapshot subvolume, which is untested, and `snapper undochange`. `undochange`, SysGuides' way to undo a dnf transaction, restores files without their SELinux labels: in the VM spike, undoing an update that included systemd left `/usr/lib/systemd/systemd` labeled `lib_t` rather than `init_exec_t`, and the VM froze at boot until booted permissive. Every rollback procedure relabels afterward.
- [ ] Document the upgrade and rollback routines, then upgrade odroidh3plus to Fedora 45.

### 8d. Runner second pass, capability tests, and skill

- [x] Run the host's playbook twice from the synced working tree, asserting zero changes on the second run via Ansible JSON output: `apply --check-idempotence` (2026-12-27).
- [x] Capability tests: done 2027-01-01, and all 24 pass on desktop22. [`capability-test-plan.md`](docs/.archive/capability-test-plan.md) is the plan, now archived. Ideas for more tests are below. It includes the [spike's Phase 4 list](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md). The hardware checks are in step 7b.
- [ ] Run the capability tests on the other hosts, once each has pulled them: `h a 2 --test`.
- [ ] After the next nightly run, check on each host that it was not stopped by "Local modifications exist".
- [ ] Decide whether the capability tests also run after the nightly run. Step 6 of the archived plan has a proposal and the open questions.
- [ ] `odroidh3plus-retroarch-vm`: `vm-test.py test` fails because the kernel rejects the key of the `xone_wired` module. `vms/kslauncher.toml` turns Secure Boot off for this reason, so the VM is probably older than that setting. Create it again.
- [ ] A baseline: each host's current playbook and the capability tests, run in its VM and snapshotted (`playbook-applied`), recorded before any role changes.
- [ ] A skill for `kslauncher` + the `vms/` runner, replacing `test-bootc-image`, for both agents.

#### Ideas for more capability tests

The current tests are enough for now, decided 2027-01-01. Add one when something breaks without a test noticing, and keep `h t` below 10 seconds.

- [ ] `onepassword`: `op` finds the account, and the SSH agent offers a key. To decide: no role sets up the SSH agent, `.bashrc` starts another one, and no VM has an account, so this can only be written and tried on a real host.

The rest are quick, but less likely to break, or less important. The times are for the commands alone, measured once on desktop22 as the agent user, 2027-01-01:

- [ ] `cli`: `agg`, `pyroclear`, `resvg`, and `yazi` start. `locate` finds a file, and none below a `.git` directory. (0.1 s)
- [ ] `emacs`: `align-tables` aligns a table, and exits with status 3 for one that is too wide. (0.1 s)
- [ ] `fonts`: each font that Kitty, Emacs, and the desktop use is found. (0.1 s)
- [ ] `gui`: the printing system answers, and Kitty and Wayscriber start. (0.1 s)
- [ ] `python`: `ruff` and `ty` each report a mistake. (0.2 s)
- [ ] `gui`: Chrome loads a page without a window. (0.3 s)
- [ ] `antigravity`: it starts. (0.3 s)
- [ ] `dnf`: `sean` can search packages without `sudo`. (0.4 s)
- [ ] `rust`: `cargo` builds and runs a program. (0.5 s)
- [ ] `ansible_pull`: the installed Ansible accepts this host's playbook. (0.6 s)
- [ ] `podman`: a container resolves names, and writes to a mounted directory as `sean`. (0.5 s each)

**Left out:**

- **Too slow:** starting a VM, and what a VM can reach. Step 8f checks the second by hand. Also Neovim in more languages and Eglot, at about a second each, every DNF repository, and a scan for Wi-Fi networks.
- **Needs another user's account, and a screen or a login:** RetroArch as `retrogaming`, and Codex as `ai-health-monitor`.
- **Needs something that is often missing:** `tailscale`, which is normally off, a Samba password, and a push to GitHub.
- **Covered elsewhere:** the libvirt hook, by `check-agent-user.sh`. What `dnf_automatic` and `ai_health_monitor` do, by `MONITORING.md`.
- **Unreliable:** whether Zoom finds its libraries. `ldd` reports a failure for an installation that may be fine.
- **Unlikely to break by themselves:** a package from `rpm_fusion`, the bash completions, `h logs`, and the kernel modules for controllers.

### 8e. Revisit the first pass of the VM bootstrap and testing

`vms/vm-test.py` and its fleet were written quickly on 2026-12-27, and using them for step 4's roles showed what they lack. Do this before 8c and the rest of 8d, which build on them.

Problems found:

- [x] **The idempotence check does not say what changed.** It prints only the number of changes and discards the JSON that names the tasks. Print each changed task with its role, its item, and its diff. Done 2027-01-01.
- [x] **A failed second run shows nothing.** Its output is captured, and `main` turns the error into an exit code without printing it. Print the failed task and its message. Done 2027-01-01.
- [x] **The first run has no summary.** Finding what it changed or where it failed means reading the whole output, and no log is kept. Report the changed and failed tasks at the end, and save each run's full output to a file. `h test` does not save one either. Done 2027-01-01.
- [x] **`sync` copies files that Git ignores,** so the VM differs from a host that pulled the repository. It copied `machine-specific.conf` links that belong to the workstation: a broken one made `ansible_pull` fail, and Kitty's pointed at the wrong host and caused a false change. It also copies `.agent-shell/`, whose transcripts have no place in a VM. Sync tracked files, plus untracked files that are not ignored, and still delete what was removed. Done 2027-01-01.
- [x] **One role cannot be tested alone.** `--tags` does not help, since the roles are not tagged. Each test of a role or of a `tasks:` section needed a playbook written by hand in the VM, and one failed because it lacked `core`, which sets `is_graphical_system`. Add an option that runs named roles with `core` and the host's variables, and one that runs only the `tasks:` section. Done 2027-01-01, for `pre_tasks:` instead, where such tasks are now.
- [ ] **Tests start from whatever the last one left.** `apply` reverts only with `--revert`, and tests on 2026-12-29 ran in a VM with leftovers from earlier ones, such as an installed `wofi`. Revert to a named snapshot by default, with an option to keep the VM's state (8a's snapshot policy).
- [ ] **Cleanup tasks need an old state to clean up.** The `playbook-applied` snapshot, or one of a host before a change, can provide it. Decide how a test sets up what a real host has, such as old packages and links, and check that the setup worked: one test passed without testing anything because `dnf` had refused to install the old packages.
- [ ] **The VMs do not match the desktops' Fedora release.** Every workstation VM installs Fedora 45, while desktop22 and desktop25 run 44, where packages and versions differ. `nwg-panel`, for example, exists only in 44. Either give those two Fedora 44 until step 7, or accept the difference and write it down.
- [ ] **The snapshots are out of date.** On desktop25, `x1carbon18-kde-vm`'s `playbook-applied` is from 2026-12-28, before most of step 4, and the VM's current state is from the tests above. Revert it, apply the current playbook, and take the snapshot again. Decide how often to do that. `desktop25-kde-vm`'s `playbook-applied` on desktop22 is too old as well: it lacks the Ansible collections, so the whole playbook fails until `--role ansible_pull` has run.

Also decide or check:

- [ ] VMs, their snapshots, and `kslauncher`'s generated keys exist only on the machine that created them. On another machine, start from "Typical Workflow" in `vms/README.md`, or decide that testing happens on one machine.
- [ ] Only `x1carbon18-kde-vm` exists on desktop25. Create and test the other three: desktop22's and desktop25's playbooks include `gaming` and `network_storage`, and odroidh3plus's has its server roles, which no VM test on desktop25 has covered.
- [ ] Bootstrap: check that `vm-test.py bootstrap` still matches the host steps in `docs/fedora-install-snapper-support.md`, that running it twice is safe, and that it is clear when a new VM is ready for `apply`.
- [ ] **`apply` races the VM's metadata refresh.** On 2026-12-29, `dnf-makecache.service` ran shortly after the VM booted and replaced RPM Fusion's metadata while a package task was reading it, so the run failed with `cannot open file`. `ansible-pull.service` starts after `dnf-makecache.service` on the hosts. Have `apply` wait for it too.
- [ ] A full `apply --check-idempotence` is slow. Measure where the time goes before deciding what to shorten, such as reusing a package cache.
- [x] Add tests for the runner's own logic: which files `sync` sends, how results are parsed, and its exit codes. Done 2027-01-01.
- [ ] New commands for `vm-test.py`, agreed 2026-12-31, and built in this order:
  - `run VM [--as sean|root|agent] -- COMMAND`, or `--script FILE`: starts the VM if needed, runs the command in it with a time limit, and passes on its exit status.
  - `test VM`: failed systemd units, and the capability tests, as [`capability-test-plan.md`](docs/.archive/capability-test-plan.md) describes. It replaces the `check VM` that was agreed here first. Done 2027-01-01.
  - `verify VM`: returns the VM to `playbook-applied`, applies the whole playbook twice, runs `test`, and shuts the VM down. It stops at the first failure and leaves the VM running. `verify --save` replaces the `playbook-applied` snapshot, only after everything passed.
  - `--stop` on any command shuts the VM down afterwards. `apply` without a revert prints a reminder that the VM was not reset.
  - Afterwards: `vms/README.md`, a short skill for agents (the one in 8d), and `AGENTS.md`, which names `verify` as the final check. Test with unit tests, and with changes that are broken on purpose in a VM.
- [ ] `refresh`, from the archived workflow plan: returns a VM to `playbook-applied`, installs its updates, reboots, applies `main` as on GitHub, requires 0 changes on a second run, and then replaces the snapshot. If a step fails, the old snapshot stays.
- [ ] Several VMs at once, each with its own log and list of changes.
- [ ] Update `vms/README.md` with what changes.

### 8f. Isolate the VMs' network

VMs run tasks that nobody has reviewed, so they should reach the internet, but not the home network, the tailnet, or the VM host's SSH. This guards against a mistaken or prompt-injected task in a VM, not against an agent that sets out to get around it: the `libvirt` group can also define networks.

Design, 2027-01-01, in the `libvirt` role:

- Two firewalld policies, as XML files in `/etc/firewalld/policies/`, since `ansible.posix.firewalld` does not manage policies. Both apply to what comes from the `libvirt` zone, where libvirt puts each network's bridge.
  - To any other zone: reject `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `100.64.0.0/10` (Tailscale), `fc00::/7`, and `fe80::/10`.
  - To the host: reject the `ssh` service. The zone already rejects everything else except ping, DHCP, DNS, and TFTP.
- A handler checks the configuration, reloads firewalld, and then runs a `virsh` network command. A reload forgets which zone a bridge is in. libvirt puts it back, but only while `virtnetworkd` runs, which the `virsh` command sees to.

Tried in `desktop25-kde-vm` 2027-01-01, over TCP and IPv4, with network namespaces in place of a VM, the home network, the tailnet, and the internet: the internet, DNS on the host, and connections from the host to the VM still worked, and the rest was rejected.

- [x] Decided 2027-01-01: the policies cover every libvirt network. VMs still reach the internet and others on their own network.
- [x] The `libvirt` role has the policies. Tested in `desktop25-kde-vm` 2027-01-01 on its own libvirt network, also after a reboot: the internet, DNS, DHCP, another VM on the same network, and the host's connections to a VM work, while a private network outside, a stand-in for the tailnet, and the host's SSH are rejected. IPv6 is untested, since these networks have none.
- [ ] On each VM host, after `h apply`: from a VM, `dnf` works, while odroidh3plus, the router, and the host's SSH do not answer, and `vm-test.py apply` still works. Check again after a reboot.
  - [x] desktop22, 2027-01-01: all of these, and one VM still reaches another on the same network. A reboot of the host itself is not checked.

## 9. Workflow, part 2

- [x] CI: a non-goal, decided 2026-12-11. GitHub hosted runners list nested virtualization as experimental/unsupported (and 14 GB disk / 10 GB cache would force rebuilds), self-hosted runners on public repos carry fork-PR risk, self-hosted GitLab pull mirroring is paid, and changes are already tested in VMs before commit.
- [ ] Rehearsed updates: the VMs stage and apply each update first, from their baseline snapshots, and run the capability tests, before the hosts' schedules stage it.
- [ ] More checks for `mise run`, after step 12. `ansible-lint`, the playbooks' syntax, and `shellcheck`, also for templates, were added 2027-01-01, as were checks of the Lua code, and `emacs:test`, `nvim:test`, and `editors:test`, which are not part of `check`. Tasks are named `LANGUAGE:VERB`. These were tried that day:
  - `kslauncher validate` in `vms/`, in `mise run check`, skipped where `kslauncher` is not installed. It passes.
  - Perhaps a script for this repository's conventions: no task name contains `changed`, and links in Markdown files work. One link outside the archive is broken, in `docs/guides/windows/windows11-setup.md`. A check for lowercase task names needs exceptions, since 16 names contain capitals, such as `CLI` and `GUI`.

## 10. Screen annotation for presentations

The `gui` role installs Wayscriber, but it does not yet work the way presentations need.

I'm not married to wayscriber if there is a different tool that gives me the workflow I want, but I will describe the workflow in a wayscriber-ish way because that is what I know.

- I press a global keybinding (we'll add it to the KDE.org manual settings)
- App launches, no visible change until I start drawing. No UI or anything -- or UI appears on other monitor if there is one attached.
- I can immediately start drawing, default click is free hand red line
- I can easily access arrow, blue line and box by pressing a key or holding a modifier
- I can press a key to show the GUI and select other colors/shapes/etc.
- I press ESC and the screen is cleared and the app is closed or minimized or whatever
- Next time I press the global keybinding the app launches clean no previous marks
- All this must work while in a zoom call or (future) obs screen recording.

Research the available tools. If the newest version of wayscribe can handle that workflow, let's continue to use it. If another app can do that workflow more easily, let's switch. If we stay with wayscriber, I probably want to migrate it to pinned_install instead of the repo approach.

- [x] Decided 2027-01-01: keep Wayscriber. Version 0.9.34 does all of this with configuration alone. Inkpane comes closest otherwise, with the same keys and an Escape that clears the screen, but it is two months old and has almost no users. MagicScribe has no arrow, Glaze only a brush and an eraser, and Gromit-MPX needs XWayland.
- [x] `dotfiles/wayscriber/config.toml` has the configuration, and the `gui` role's README the keys. The `gui` role installs Wayscriber with `pinned_install`, and removes the former package, repository, signing key, and background service. Tried 2027-01-01 in a virtual Plasma desktop with two monitors, also over a fullscreen browser and in a screen recording by Spectacle. The role was tested in `desktop25-kde-vm`.
- [ ] On each desktop, after `h apply 2`: log out and in, which ends the former background service, and set the shortcut as [`kde.org`](docs/guides/kde/kde.org) describes. Delete `~/.config/wayscriber.old`, if there is one.
- [ ] Try it in a Zoom call that shares the whole screen, and later in OBS.
- [ ] Once every desktop has run it, delete the removal block from `pre_tasks` in `desktop22.yml`, `desktop25.yml`, and `x1carbon18.yml`.

## 11. Coding agents

Agents that work on development run as a user of their own, `dev-bot3246`, in agent-shell and in a terminal. Finished 2027-01-01. [`agent-user.md`](docs/.archive/agent-user.md) is its plan, now archived. This step was first deferred to the very end, on 2026-12-29, because running agent-shell's agents as another user looked complicated.

- [x] Check that agent-shell can run an agent as another user. It can, tested in a VM 2026-12-30: [`agent-user-spike.md`](docs/.archive/agent-user-spike.md).
- [x] Decided 2026-12-30: agents get a user of their own, `dev-bot3246`. [`agent-user.md`](docs/.archive/agent-user.md) is the plan, and replaces the rest of this step. The spike's design, never built, is [Phase 18](https://github.com/seantwie03/homelab-automation/blob/bootc-spike-2026/immutable/migration/README.md#phase-18-coding-agent-user): no `sudo`, no access to `sean`'s home, no GitHub credentials, and checkouts shared in `/srv/s`. Its GID for the shared group, 5568, is now the `ai-health-monitor` group's on x1carbon18.
- [x] Decide what the agents' user needs beside `sean`. Done 2026-12-31: the `agent_user` role installs mise's tools, `align-tables`, and the harness settings for it. Anything else is added when an agent needs it.
- [x] A VM of odroidh3plus for agent tasks on the server. Done 2026-12-31: `odroidh3plus-retroarch-vm`, which [`vms/README.md`](vms/README.md) describes. Standing up GitLab there, from its Omnibus container image, would be a task of its own.

## 12. Easier `h test` runs, with reports

Done 2027-01-01, except for checking the first nightly runs. The user ran `h t | tee /tmp/ht1.log && h t | tee /tmp/ht2.log` for every change, and wanted `h t 2` to do that: run twice, stop if the first run fails, and keep logs that both `sean` and `dev-bot3246` can read and that `h l` shows. The user agreed to this design, including the cleanup, the suspend blocking, and the colors.

### What is there now

- `h` is `roles/system/ansible_pull/templates/h.sh.j2`, with its completion in `h_completion.bash.j2`. The nightly run is `ansible-pull.service.j2`, and `ansible-pull-notify.sh.j2` sends its desktop notification. All four hosts use the role.
- `h` ends with `exit 0`, so `h t` reports success even when the playbook failed.
- `h l [n]` opens a summary and the newest `n` files that match `/var/log/ansible-pull/*.log`. Its `awk` code looks for `"changed": true`, which only `--verbose` prints. The nightly service uses `--verbose` and `h t` does not, so `h l` would list no changes for a test.
- `/var/log/ansible-pull` is `root:wheel` with mode 0775, and its files are readable by everyone. So `sean` can write there, and `dev-bot3246` can read.
- The notification takes the newest `ansible-pull-*.log`, and cuts its counts out of the `PLAY RECAP` with `grep`. It cannot name the task that failed, and it says nothing when a run ended without a recap.
- `vms/callback_plugins/vm_report.py`, now `callback_plugins/run_report.py`, already does this better for the VMs: it writes one JSON object for each changed, failed, or ignored task, or loop item, and a last line with the number of changed tasks. A file without that last line is incomplete. `parse_report` and `format_report` in `vms/vm_runner.py` read it.
- **Log cleanup does not work.** The role's `logrotate` rule should delete logs after 30 days, but every log has a unique name, so after `logrotate` renames one (`.log-20260615`), it never looks at it again. desktop22 had 440 files, 157 MB, back to November 2025. The renamed logs also disappear from `h l`.

### The design

- [x] **First, the same Python checks for the whole repository.** Done 2027-01-01, and applied twice in the VMs of desktop25 and odroidh3plus; the second run made 0 changes. Only `vms/` had them. Move `vms/pyproject.toml`, `vms/uv.lock`, and `vms/mise.toml` to the top of the repository, so that there is one configuration, one lock file, and one `mise run check` for everything. Do this before moving the plugin out of `vms/`.
  - It adds four scripts: `hide_psx_discs.py` (`retrogaming`), `qemu-hook.py` and `start-latest-snapshot.py` (`libvirt`), and `refuse-libvirt-commands.py` (`agent_user`). Tried 2027-01-01 with the rules of `vms/`: one unsorted import, three files to reformat, and one error from `ty`, which cannot find the `libvirt` module. Fedora's `python3-libvirt` provides that one, so let `ty` accept the missing import in that file only. From the top of the repository, `ty` takes the `libvirt` role's directory for the module instead, so `pyproject.toml` has it treat the import as `Any` in that file.
  - Adjust the paths for `ty`, pytest, and coverage, and rename the project. The coverage limit stays on `vm_runner` and the plugin; the four scripts need no tests for this.
  - The `ec` task checks the whole repository, decided 2027-01-01, with the `ec` that the `ansible_pull` role installs. It takes under 0.1 seconds and finds no errors, so `AGENTS.md` no longer advises against it.
  - The reformatted scripts are installed on the hosts, so the next `h t` changes them, and restarts `virtqemud` for the hook. Running VMs keep running.
  - Update `AGENTS.md` and `vms/README.md`, which say to run `mise run check` in `vms/`.
- [x] **One callback plugin, `run_report`,** for the VMs, `h t`, and the nightly service. Done 2027-01-01 for the VMs, which use it; `h t` and the service followed the same day. Move `vm_report.py` out of `vms/`, to `callback_plugins/` at the top of the repository, rename its variable to `RUN_REPORT_FILE`, and add totals for ok, failed, unreachable, skipped, and ignored to the last line. Add the details that `--verbose` prints today: the whole result of each task that ran, also of those that changed nothing, and only the name of each skipped one. `parse_report` then has to skip the entries that are neither changed nor failed. Check that a task with `no_log` stays censored, since everyone can read these files. Update `vm_runner.py`, its tests, and its type checks.
  - Turn it on with the environment: `ANSIBLE_CALLBACK_PLUGINS` with the absolute path, `ANSIBLE_CALLBACKS_ENABLED=run_report`, and `RUN_REPORT_FILE`. `ansible-pull` passes its environment on to `ansible-playbook`, tried in a VM 2027-01-01. `sudo` needs the variables on its command line, as `h t` already does with `PYTHONUNBUFFERED`.
  - A task's error is in its `result`, as `msg` and `stderr`. A failure that a `rescue` section handled is also listed as `failed`; only the totals tell them apart, and only in a run that succeeded are all of them `rescued`.
  - `vm_report` left out changes by modules whose result has a `results` key, such as `dnf`. `run_report` lists them.
  - Ansible does not load the plugin for the `git` step with which `ansible-pull` starts. If that step fails, such as for uncommitted changes or a failed download, there is no report. **A missing or incomplete report always means that the run failed.**
- [x] **A report beside each log,** with the same name: `.log` for reading, `.jsonl` for programs. Use seconds in the names, since the nightly service's names end at the minute.
- [x] **A log that is easy to read.** Remove `--verbose` from the nightly service, so that its log looks like that of `h t`, which never had it. The details are in the report. `--diff` stays, and so do skipped tasks: the user wants all of `ansible-pull`'s output in the log and the terminal, to see when a task was skipped that should not have been.
- [x] **Searching a log for `changed` finds only changes.** The user searches upwards for it after a run, and task names with that word get in the way.
  - Add a rule to the task name conventions in `AGENTS.md`: a task's or handler's name never contains the word `changed`.
  - Done as `list of updated pinned tools is empty at first` and `{{ tool.name }} is listed as updated`. Rename the two that have it, both in `roles/system/pinned_install/tasks/`: `changed pinned tools start empty` in `versioned_install.yml`, and `{{ tool.name }} is listed as changed` in `tool.yml`. They run for each pinned tool, so desktop22's log had 22 such lines in a run that changed nothing. Look for the old names elsewhere, such as in READMEs.
- [x] **`h t [count] [playbook]`:** `h t`, `h t 2`, `h t desktop25.yml`, and `h t 2 desktop25.yml` all work, and even a single run is logged.
  - Each run prints live and is saved as `/var/log/ansible-pull/test-<date and time>.log`. The prefix keeps it out of the notification, which reads `ansible-pull-*.log`.
  - It stops at the first failed run and exits with that run's status. Use `pipefail`, or `tee` hides the failure.
  - All of `ansible-pull`'s output is still shown. After each run, the same summary follows that `h l` shows on its first page: the totals, then the names of the changed and failed tasks, with their loop items. With a count of 2 or more, the last line compares the runs, such as `Run 1: 2 changes. Run 2: 0 changes.`
  - With a count of 2 or more, it exits with an error if the last run still changed something, so that `h t 2 && h c` commits only after a clean second run.
  - Reject a count that is not a positive number. Update the usage text and the completion.
  - Block suspend during a run with `systemd-inhibit`, as the nightly service does. Ctrl-C must still stop the run.
  - Keep colors in the terminal, which `tee` turns off, with `ANSIBLE_FORCE_COLOR`. The log stays plain text.
- [x] **`h l [n]`** builds its summary from the reports, for tests and nightly runs alike. One function in `h` prints it for both `h l` and `h t`. It is meant to be read at a glance, so it has no diffs or results; those are in the log and the report. A log without a report is still listed, and the summary says that it has none. The `awk` code goes away.
- [x] **The notification** reads the report. It names the task that failed, and it also reports a run that stopped before finishing. Its two checks of the log's text stay, for uncommitted changes and for a failed download, because those runs have no report.
- [x] **`jq`** reads the reports in the scripts. The `cli` role installs it on every host, but `ansible_pull` should install it too, since it now needs it.
- [x] **Cleanup,** agreed 2027-01-01. Replace the `logrotate` rule with a `systemd-tmpfiles` rule that deletes logs and reports 30 days after they were last written. Its first run deletes all older logs on every host, including the ones that `logrotate` renamed. A temporary `pre_tasks` section in each playbook removes `/etc/logrotate.d/ansible-pull`. Delete it from each playbook once that host has run it; done on desktop25 2027-01-01. `ai_health_monitor` now installs `logrotate` itself, which it relied on this role for.
- [x] Update the role's README and MONITORING, `vms/README.md`, and `AGENTS.md`, whose workflow says to run `h test` twice. Check `.agents/skills/check-homelab-host` too, which reads the recap.

Two other ways were considered. A systemd service for tests would survive a closed terminal and could take Snapper snapshots, but needs a new unit and extra work for Ctrl-C. Ansible's own `ANSIBLE_LOG_PATH` keeps the colors, but puts a prefix on each line and misses errors from `ansible-pull` itself.

### Testing

- [x] Unit tests for the plugin and its reader, with `mise run check`. In a VM, a playbook with failed, ignored, rescued, skipped, looped, and `no_log` tasks gave the same totals as Ansible's recap, and no secret was in the report.
- [x] In a VM, `h t`, `h l`, the service, and the notification with the real `ansible-pull` and small playbooks: a clean run, a run with changes, a failed task, a syntax error, a run that is killed, Ctrl-C, uncommitted changes, and a failed download. Done 2027-01-01, for the exit status each time, and that `dev-bot3246` can read the logs. The cleanup rule deleted only old files.
- [x] The user runs the real `h t 2`. The first time, `h t` has to be run by itself once, because the installed `h` is still the old one. Done on desktop25 2027-01-01: 1 change, from a commit that had just been pulled, then 0. The diffs in the report had color codes, which `run_report` now removes.
- [ ] The first nightly run on the other hosts starts with the old service and ends with the new notification script, so it has no report. The notification then says that the run is complete and has no report, since systemd passes the service's result to the script. Tried in a VM; check it on the hosts.

`desktop25-kde-vm` and `odroidh3plus-retroarch-vm` are on desktop22, and VMs do not move between machines. desktop25 may still have an `x1carbon18-kde-vm` from 2026-12-28, with an old snapshot. On another workstation, see what `virsh -c qemu:///system list --all` shows, and create a VM by "Typical Workflow" in `vms/README.md` if needed.
