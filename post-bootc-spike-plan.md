# Post-bootc-spike plan

## Decision

The homelab stays on standard Fedora, with ansible-pull and this repository's roles. The bootc spike under `immutable/` got x1carbon18 running from a bootc image with every role ported except `network_storage`. That experience showed the cost of an image-based OS for workstations whose software changes often: every program costs either deliberation, to keep it out of the image, or an image rebuild, VM tests, a download, and a reboot of every host, to put it in. `immutable/docs/pros_cons.md` has the full assessment.

The spike's final state, with imgman, the images, the kickstarts, the overlay roles, and the migration plan, is commit [`dd6fba5`](https://github.com/seantwie03/homelab-automation/commit/dd6fba5a6ea864a85a10af90ba53fdeb99fd3062) (2026-12-10). Everything under `immutable/` is removed at the end of this plan, but stays readable in that commit.

## Goals

- Document the spike thoroughly, so that a redo in a couple of years starts from what was learned rather than from zero.
- Bring the spike's improvements into the root roles, including what the coding agent's users need beside `sean`.
- Keep the workflows the spike introduced: a VM for every host to test changes in, capability tests, and CI.
- Leave no spike code in the repository.

## Order

The VM test loop comes first after the documentation, because the later steps are verified in it: staged updates need their behavior checked before any host runs them, and each role is ported and checked in a VM of its host, by running the playbook and the capability tests, porting the role, running them again, and inspecting the VM over a shell. The rest of the workflow work, such as CI, waits until the roles are settled. `immutable/` is deleted last, because x1carbon18 runs `immutable/x1carbon18.yml` until it is reinstalled with standard Fedora.

## 1. Document the spike

`docs/bootc-spike-2026.md`.

- [x] Tag commit `dd6fba5` as `bootc-spike-2026` and push the tag. A tag names the spike's final state and keeps it reachable on GitHub whatever later happens to `main`. The spike's early planning is on the `immutable` branch, last commit `35aefb3` (2026-09-26), which a second tag, `bootc-spike-2026-planning`, keeps too. The document links to the tags rather than to bare commits. Done 2026-12-11: both tags are on GitHub, pushed over SSH as `h c` pushes, since `origin` is ansible-pull's HTTPS URL.
- [ ] What was built and why: the goals, the architecture decisions (D1 to D9), the images and their build scripts, the kickstarts, imgman, the overlay roles, and the install rules, each linked to its files in commit `dd6fba5`.
- [ ] What was learned: the findings from building, testing, and running x1carbon18, such as the `/var` and `/run` lint rules, the `/opt` and fixed-group requirements, Flatpak sandbox limits, the image layer costs, and the problems the VM tests caught.
- [ ] Why the spike ended: the pros and cons, folded in from `immutable/docs/pros_cons.md`, including the Distrobox, Nix, and standard Fedora analyses.
- [ ] Redoing the spike: where to start, what to re-check in a couple of years (bootc, composefs, rechunking, CI publishing and signing, NVIDIA modules, Flatpak integration, and the cost of an image change), and what made this attempt painful.
- [ ] Two inventories that become this plan's checklists: the role improvements to port (step 5), and the workflow ideas to keep (steps 2 and 7).

## 2. Workflow, part 1: the VM test loop

A new script, designed from scratch with imgman's lessons, replaces imgman.

- [ ] Design the script's API in a short design document before writing code. imgman's command structure, checks, and exit codes are the starting point to argue with, not to copy.
- [ ] Standard Fedora kickstarts for every host, odroidh3plus included, with the same user and the same disk layout as the real machine, and data disks that stand in for real ones where a host has them.
- [ ] The core commands:
  - install a host's VM from its kickstart;
  - take, list, and revert to named snapshots of it, such as one after the install and one after the baseline converges. The VM keeps its state between sessions, so work in it can continue across days, unlike imgman's overlays, which discarded every change when the VM stopped;
  - open a shell in it, or run a command;
  - copy the working tree in and run the host's playbook twice, expecting no changes on the second run;
  - run the capability tests.
- [ ] Testing reverts to a named snapshot first, unless told not to, so a test never passes because of something an earlier session left in the VM that the real host lacks.
- [ ] Capability tests, starting from the spike's Phase 4 list: Neovim attaches `ts_ls` in a TypeScript project, a login shell starts without errors, rootless Podman runs a container, and names resolve through NextDNS. Add per-host checks as roles need them.
- [ ] A baseline: each host's current playbook and the capability tests, run in its VM, recorded before any role changes.
- [ ] A skill for the new script, replacing `test-bootc-image`, for both agents.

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
- [ ] Verify in the VMs before any host runs it: staging without a reboot, re-staging over a stored transaction and arming it again, invalidation by a package change and the daily re-staging, rebooting without updating and arming again, both snapshots, the notification, and odroidh3plus's live mode. The NVIDIA module build during an offline transaction needs desktop22 or desktop25 itself.
- [ ] Document the update routine in the `dnf` role's README and MONITORING, including `dnf5 offline status` and `dnf5 offline log --number=-1`.

## 4. Install rules

- [ ] The root `AGENTS.md` adopts the install priority list, taking each program from the highest source that has it:
  1. Fedora's repositories.
  2. A pinned release from the official source through `pinned_install`, or a verified Flatpak.
  3. A community COPR.
  4. A community Flatpak.
- [ ] Carry over the `immutable/AGENTS.md` rules that still apply on standard Fedora, such as `0700` directories in home directories, the shell completion exception for mise, `/usr/local` for tools every user shares, and the home directory rules for tools that update themselves.

## 5. Port the role improvements

One role at a time, in the VM test loop: baseline, port, run the playbook twice and the capability tests, inspect over a shell. Then the role reaches `main`.

- [ ] Port in dependency order: `pinned_install` and `mise` first, then the roles that use them, such as `cli`, `nodejs`, `python`, `rust`, and `dotnet`, then the rest from step 1's inventory, such as `fonts`, `ai`, `gui`, `flatpak`, `libvirt`, and `btrfs`.
- [ ] For each role, decide what the coding agent's users need beside `sean`: tools that every user shares, in `/usr/local`, and tools each user installs for itself, such as the agents that update themselves.
- [ ] Packages the overlay roles left to the image become package tasks again under the install rules, where Fedora packages them.
- [ ] Each ported role's README and MONITORING describe it on standard Fedora.

## 6. Reinstall x1carbon18

- [ ] Reinstall x1carbon18 with standard Fedora, from its kickstart, and run the root `x1carbon18.yml`.
- [ ] Run the capability tests and the hardware checks on the laptop.

## 7. Workflow, part 2

- [ ] CI runs the VM test loop for playbook changes on GitHub's KVM runners: install each host's VM, or restore a cached disk at its baseline snapshot, run its playbook twice, and run the capability tests.
- [ ] Rehearsed updates: the VMs stage and apply each update first, from their baseline snapshots, and run the capability tests, before the hosts' schedules stage it.
- [ ] A VM of odroidh3plus for agent tasks on the server, such as standing up GitLab from its Omnibus container image.

## 8. Remove the spike

- [ ] Fold any remaining keepers from `immutable/` into the root.
- [ ] Delete `immutable/`, imgman included, and what refers to it: the `test-bootc-image` skill, settings, and mentions in the root `README.md`, `AGENTS.md`, and elsewhere.
- [ ] Check that `docs/bootc-spike-2026.md` links only to commits that still hold what was deleted.
- [ ] Delete published images from github
