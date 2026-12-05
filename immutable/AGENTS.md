# AGENTS.md: bootc overlay

These rules apply to files under `immutable/`. They add to the root `AGENTS.md`
and override it where the two conflict. At the end of the migration they are
merged into the root `AGENTS.md`.

## The overlay

`immutable/` mirrors the future repository root for bootc hosts. Read the plan
in `immutable/migration/README.md` before starting migration work.

- Add a file here only when it is new or replaces a root file. Unchanged files
  stay at the root; overlay playbooks resolve root roles through
  `immutable/ansible.cfg`.
- To change a root role for bootc hosts, copy the whole role here first. Do not
  edit root roles to suit bootc hosts, because traditional hosts still run them.
- Root files must not depend on anything under `immutable/`, except agent
  skills: they live in the root `.agents/skills/`, because Codex discovers
  skills only under the directory it starts in.
- Docs under `immutable/` give paths as they will be after the move to the
  root, such as `images/hosts.toml`. Until then, prefix them with
  `immutable/`.
- Material that only matters during the migration goes in
  `immutable/migration/`. Nothing outside of this file and `immutable/migration`
  should mention the migration. Instead, documents, comments, etc. should be
  written as if it were developed for immutable from the beginning.

## Image or runtime

The image owns everything that installs software or writes under `/usr`, apart
from `/usr/local`: packages, repositories and their signing keys, kernel
modules, compositors and display managers, units enabled on every host that
uses the image, and the Ansible bootstrap.

Runtime roles own `/etc`, `/var`, `/usr/local`, and home directories: host
configuration, per-host service enablement, mounts, users and groups,
Flatpaks, scripts, user-space tools, and dotfiles.

Install software with the `pinned_install` role (D4 in `immutable/docs/architecture.md`), except:

- Install it in the image when it ships only as an RPM, it must run from `/opt`, something in the image needs it, or it integrates with the OS.
- Install it in the image when it is a basic tool that rarely gains features, Fedora packages it, and any recent version will do, such as 7-Zip or `wget`. Image builds keep it current, with no version to bump.
- Install it as a Flatpak when it's a graphical app that Flathub verifies, or that more than 25,000 people install a month, by Flathub's statistics. The image rules above come first.
- Install it with mise when it's a development tool whose version can differ from project to project.
- Install it with a bespoke Ansible task when it updates itself, such as Claude Code. The task runs the software's own installer once, into the user's home, and leaves updates to the software, since pinning a version would undo every update.

Ask before adding anything to the image, even when one of these rules allows it. An image change costs a rebuild and a test of every host, and `images/scripts/base.sh` installs on every host, so it holds only what every host needs. Software one role needs belongs with that role, and software only some images need belongs in those images' own scripts.

A development tool that also updates itself, such as Rust, which rustup updates, goes with mise. Flatpak updates the apps it installs, so a graphical app whose upgrades must be chosen, such as Kitty, which teaching depends on, goes through `pinned_install` even if Flathub has it. Any app can also be tried out as a Flatpak first.

Software that integrates with the OS includes kernel modules and drivers, system services with their units and SELinux policy, and PAM or polkit modules. Google Chrome is in the image because 1Password's browser integration needs it outside a Flatpak, and Zoom because its programs look for their files under `/opt/zoom`.

Runtime roles must not:

- Install or remove packages (`ansible.builtin.package`, `dnf`, `rpm_key`,
  `yum_repository`).
- Write under `/usr`, except `/usr/local`, which every image links to
  `/var/usrlocal`.
- Run `pip` or `npm -g` installs outside a user's home directory.
- Create directories directly under `/`. Mount points and shared data go under
  `/srv`.

Scripts that systemd, root, or `sudo` run, and tools that every user shares, go in `/usr/local/bin`. Tools that update themselves, and tools only one user needs, go in that user's home directory.

When a runtime role needs a package that only the image can provide, add the package to the image build and list it in the role's README as an image requirement.

## Standard Fedora

Runtime roles also work on a standard, package-based Fedora install when that is convenient, such as listing a path both under `/home` and under `/var/home`, where bootc hosts keep home directories. A role that does not support standard Fedora says so in its README, with the reason. Runtime roles never install packages, so on standard Fedora the packages a role's README lists as image requirements must be installed some other way.

## Home directories

A role creates the directories it needs inside a user's home with mode `0700`, owned by that user. Fedora creates home directories `0700`, which the `core` role keeps; `0700` inside keeps a home's contents private even if the home directory is ever opened, for example to other users or the coding agent. Two roles that create the same directory must give it the same mode, or each run changes it back and forth.

## Shell completions

The root completion rules apply, with one exception: a tool that mise manages gets a one-line loader in `/usr/local/share/bash-completion/completions/<command>`, such as `source <(npm completion 2>/dev/null)`, instead of a file generated once per version. Its version depends on the current directory, and the loader runs whichever version is active there.

## Image builds

Follow "Changing an image" in `immutable/images/README.md`. Its signing-key
rule replaces the root repository-signing-key conventions for images, which
assume a role installs the package at runtime.

## Paths

- Refer to the repository checkout through `playbook_path` and `dotfiles_path`, never a literal path. bootc hosts keep it at `/var/lib/homelab-automation`.

## Validation

- `ansible-lint` from the repository root, which lints every role, and `ANSIBLE_CONFIG=immutable/ansible.cfg ansible-lint immutable/*.yml`, which checks the overlay playbooks against the overlay's roles. The root run skips those playbooks, because the root `ansible.cfg` would resolve their roles to the root roles of the same names.
- After changing anything under `immutable/images/`, run the checks in
  "Changing an image" in `immutable/images/README.md`. Use the
  `test-bootc-image` skill for the VM test.
- After changing anything under `immutable/imgman/`, follow "Changing imgman"
  in `immutable/imgman/README.md`.

## Documentation

- Durable docs for bootc hosts go under `immutable/` at their final path, such
  as `immutable/README.md`, `immutable/images/README.md`,
  `immutable/imgman/README.md`, and role README and MONITORING files.
- Write a durable doc in the present tense once the thing it describes exists.
  Until then, the design lives in `immutable/migration/README.md` and
  `immutable/docs/architecture.md`.
- Recurring health checks go in the owning role's MONITORING file, not in the
  migration plan.
