# Agent user plan

Status, 2026-12-30: agreed in outline, and comes before `vm-centric-workflow.md`, which is paused. Step 2 is done on all three workstations. The first part of step 3, the `agent_user` role, and the org files' move to `/srv/u` are done on all three workstations. Projects move to `/srv/s` as they are worked on. Step 4 is done on desktop25, but the role has changed since, so run the playbook and the check script there again. Step 5 is written, and only has to be tried in the graphical Emacs. desktop22 and x1carbon18 get steps 4 and 5 once `sean` has committed and pushed them. Step 1 does not block the others, and can wait until the agent user exists: until then, homelab work that needs a VM uses an agent running as `sean`.

Coding agents run as their own user, `dev-bot3246`, while Emacs stays `sean`. They then cannot read `sean`'s home directory, use `sudo`, or push to GitHub. This guards against a confused agent, not a malicious one. [`agent-user-spike.md`](agent-user-spike.md) has the test results, the wrapper script, the Emacs code, and the list of decisions.

The name's 3246 comes from the homelab's domain, `3246.win`. It spells `echo` on a phone keypad.

**The workflow does not change.** The user and the agent work in `/opt/homelab-automation`, as today, and `h` works as it does now. The only difference is that agent-shell, and the commands `claude` and `agy`, run the agent as another user.

[`vm-centric-workflow.md`](vm-centric-workflow.md) is a separate plan, and is paused. Nothing here depends on it.

## The design

- **`dev-bot3246`** runs every harness used for development. It has a private home directory, no `sudo`, and no GitHub login. `sean` can run commands as it without a password. `ai-health-monitor` stays separate.
- **`/srv/s` and `/srv/u`** hold the source code and the org files. There are no links to them from `~/s` and `~/u`.
- **ACLs** give `dev-bot3246` access to those two directories and to `/opt/homelab-automation`. Owners, groups, modes, and `sean`'s umask stay as they are. A later bot gets an entry of its own, only where it needs one.
- **`/opt/homelab-automation`** can be edited by `dev-bot3246`, as it can by `sean`. That is no worse than today, when agents run as `sean`. It does mean that the separate user does not protect against what is in this repository: dotfiles there are live for `sean`, and roles run as root once the user runs `h t` or commits them. Reviewing before `h t` and `h c` matters as much as it does now.
- **NFS shares** are mounted below `/srv/nfs`, which only the `networkshare` group can enter. `dev-bot3246` is not in it.
- **The wrapper** starts an agent in a systemd service of its user, so that closing the agent-shell buffer stops everything the agent started.
- **Emacs** uses the wrapper only for the harnesses that run as `dev-bot3246`, Claude Code and Antigravity. That is in `init.el`, so Kiro on the work machine is not affected.
- **VMs** are shared: `sean` and `dev-bot3246` can work on the same one. They are for teaching and testing, and nothing in them has to be protected from the agent.
- **`agent-run`** is the wrapper's name. The `agent_user` role installs it, and its [README](roles/system/agent_user/README.md) describes it.
- **Harness configuration** for `dev-bot3246` is in the role, as `copy` and `template` tasks, not in `dotfiles/`.

## Steps

### 1. [ ] Find out how the agent can run test VMs

Both users have to be able to work on the same VM, so the VMs stay in the system's libvirt, where `kslauncher` creates them now. The VMs' contents need no protection from the agent. The host does: whoever can define a VM in the system's libvirt can attach any file or disk of the host to it, `sean`'s home directory included, which gets around the agent user.

Options, in the order to try them:

- **Limited access through polkit.** libvirt can check each action separately. `dev-bot3246` may list, start, stop, snapshot, and revert existing VMs, but not define or change one. `sean` creates VMs. Check that `sean` and `kslauncher` are not affected, and that no allowed action—such as restoring a snapshot's definition, `domain.save`, `domain.core-dump`, or `domain.write` (anything that accepts XML or a host path)—is a way around the limit.
- **The `libvirt` group,** as `sean` has. This is the simplest, and the agent can create VMs too. The cost is the one above: it takes deliberate steps, so a confused agent is unlikely to do it, but nothing prevents it.

Either way, `dev-bot3246` cannot use `kslauncher`'s SSH keys, which are in `sean`'s home directory. The kickstart gives `sean` in the VM a weak password, such as `changeit`, and the agent uses it to install a key of its own. Set it only for the VMs: the same kickstart template also installs real hosts, from `vms/hardware/kslauncher.toml`.

**Done when:** `sean` and `dev-bot3246` can both reach the same VM over SSH, start, snapshot, and revert it, and `vm-test.py apply` works as `dev-bot3246`. With polkit, also: `dev-bot3246` cannot define a VM or attach a disk.

### 2. [x] Lock the NFS shares away

- [x] The `network_storage` role mounts the shares in `/srv/nfs`, which only root and the `networkshare` group can enter. The role adds `sean` to the group, and `dev-bot3246` must not join it. Written and tested in `x1carbon18-kde-vm` 2026-12-30, with a stand-in NFS server. In the old layout, another user could mount a share, read it, and write to it. Now that user can do none of these, except run `mount`, which the `user` option allows, without being able to see into the share.
- [x] Temporary `pre_tasks` in the three workstations' playbooks unmount `/srv/tier1` and `/srv/tier2`, and remove their entries and empty directories.
- [x] Done on desktop25 2026-12-30: both shares mount and unmount in the new place, and its `pre_tasks` are deleted.
- [x] Done on desktop22 and x1carbon18 2026-12-30: their playbooks ran without failures, and their `pre_tasks` are deleted. On odroidh3plus, `/srv/tier1` and `/srv/tier2` are the real directories, and stay where they are.

### 3. [ ] The agent user and the shared directories

The first part includes the wrapper, the `sudo` rule, and lingering, so that a script can repeat the spike's tests as the agent user.

- [x] Write the `agent_user` role, and test it in `x1carbon18-kde-vm`. Done 2026-12-30: the second run makes 0 changes, `check-agent-user.sh` passes, also after a reboot, and it fails when the isolation, the default ACL, or the wrapper is broken on purpose. The role creates:
  - `dev-bot3246`, with a home directory that is a btrfs subvolume, so that btrbk leaves it out.
  - ACLs on `/srv/s` and `/srv/u` for `sean` and `dev-bot3246`. The `btrfs` role creates the two directories, with or without the agent user. They are subvolumes at the top level of the file system, since a rollback of `/` leaves behind subvolumes inside it.
  - The wrapper `agent-run`, its `sudo` rule, and Git's `safe.directory` for `/srv/s`.
- [x] btrbk can keep a different number of snapshots for each subvolume: 4 hourly and 1 daily of `/srv/s` and `/srv/u`. odroidh3plus has snapshots of the org files, and GitHub has the source code, so these cover only work that has not been synced or pushed.
- [x] Run it on desktop25: the playbook twice, then `roles/system/agent_user/scripts/check-agent-user.sh` as `sean`. Done 2026-12-30: the second run made 0 changes, and all checks passed, including the X11 one, which the VM could not run.
- [x] Emacs finds the org files, done 2026-12-30: `my/org-find-directory` in `init.el` uses the first of `/srv/u`, `~/u/org`, on the work machine, and `~/u` that contains `inbox.org`. The directory alone is not enough, since `/srv/u` exists before its files have synced, and Emacs would then start a second inbox there. The work machine's setting in `machine-specific.el` still works, and is no longer needed. Emacs looks only when it starts, so restart it after a host's files move.
- [x] Move the org files on the workstations, one host at a time, by "Moving a folder" in the [`syncthing` role's README](roles/services/syncthing/README.md), with Ignore Permissions on. Without it, Syncthing sets each file's mode, which takes the agent's write access away. Rehearsed in `x1carbon18-kde-vm` 2026-12-30, against a second Syncthing in place of the server: removing the folder deleted nothing, both users could edit what arrived, and changes synced both ways. odroidh3plus keeps its copy in `/srv/tier1/docs/org`.
  - [x] desktop25, done 2026-12-30. An edit reached the phone, and one from the phone came back.
  - [x] desktop22, done 2026-12-30.
  - [x] x1carbon18, done 2026-12-30.
  - [x] `/srv/u` is the role's default for `syncthing_folders`, and only odroidh3plus sets another.
- [x] Keep agent-shell's transcripts, `.agent-shell`, out of Syncthing, done 2026-12-30: the `syncthing` role writes `.stignore` in each folder.
- [x] Add the role to desktop22 and x1carbon18, in their playbooks since 2026-12-30. It has to run before their org files move, so that the files inherit the ACL. odroidh3plus does not get the role, since no coding happens there.
- [x] Run the check script on both, done 2026-12-30.
- [ ] Move projects from `~/s` when they are next worked on. Files that are moved in, rather than created there, need the repair command from the role's README.

**Done when:** the check script passes on each workstation, a file that arrives through Syncthing is writable by both users, a change syncs both ways, and btrbk keeps the few snapshots intended.

### 4. [ ] The rest of the agent user's setup

Part 1, access to `/opt/homelab-automation` and Git:

- [x] Written and tested in `x1carbon18-kde-vm` 2026-12-30. `dev-bot3246` can edit everything in `/opt/homelab-automation` except `.git`, through an ACL. It still works after root's `git` adds files there and after the `ansible_pull` role's task "wheel group can edit".
- [x] Decided 2026-12-30: `dev-bot3246` never commits, so `.git` is read-only for it, here and in `/srv/s`. In a project, `agent-run` sees to that when it starts there, since a nightly run would be too late for a new repository. This also keeps an agent from adding a Git hook that root would run. The agent user can still rename a `.git` directory and put another in its place, so this guards only against confusion.
- [x] `/etc/gitconfig` marks `/opt/homelab-automation` as safe for every user, by the `ansible_pull` role.
- [ ] Run it on the three workstations, with the check script. Done on desktop25. The others get it together with part 2, below.

Part 2, the harnesses:

- [x] Written 2026-12-30: instructions, harness settings, and mise tools for `dev-bot3246`, and `align-tables` in `/usr/local/bin`. A new install in `x1carbon18-kde-vm` makes 0 changes on its second run, and the check script passes.
- [x] Decided 2026-12-30: no permission rules in this repository. `.claude/settings.json` and `dotfiles/antigravity` are deleted, and the hook and block list on the branch `vm-centric-workflow` are left out. The separate user, the read-only `.git`, and auto mode take their place. The branch's ground rules are in `AGENTS.md`.
- [x] No Git identity, since the agent does not commit.
- [x] Antigravity tested as `dev-bot3246` on desktop25 2026-12-30, instead of in the VM: the login is stored in a file, since the bot has no unlocked keyring, and lasts. Its `auto` mode works, reads the bot's `GEMINI.md`, and can run a command outside its sandbox when it needs the network.
- [x] Tested on desktop25 2026-12-30: Claude Code works in `auto` mode as `dev-bot3246` and reads its instructions. In Antigravity's sandbox, `uv`, `node`, and `align-tables` work. mise warns there that it cannot write to `~/.local/state/mise`, which is harmless. Podman does not work in that sandbox, and trying causes an SELinux denial (`nnp_transition`), also harmless; `agy` has to run it outside the sandbox.
- [ ] Run it on the three workstations, with the check script, and sign in to each harness by hand. Done on desktop25. On x1carbon18 and desktop22, after steps 4 and 5 are committed and pushed:

  1. Apply the playbook. The second run should make 0 changes, which `h logs` shows.

     ```sh
     h run
     h run
     h logs
     ```

  2. Check the result, as `sean`. It should end with `All checks passed.`

     ```sh
     /opt/homelab-automation/roles/system/agent_user/scripts/check-agent-user.sh
     ```

  3. Sign in as the bot. Each command prints a link to open in a browser. `agy` warns that it cannot unlock the keyring and falls back to a file, which is expected.

     ```sh
     sudo -iu dev-bot3246 agy login --no-browser
     sudo -iu dev-bot3246 claude auth login
     ```

  4. Check both logins.

     ```sh
     sudo -iu dev-bot3246 agy login --status
     sudo -iu dev-bot3246 claude auth status
     ```

  5. Restart Emacs, and start both harnesses in `/opt/homelab-automation`. `agy` may ask `sean` to sign in again too, since the role replaces `~/.config/antigravity`.

**Done when:** the playbook makes 0 changes on its second run in a VM, and the check script and the spike's Podman and mise checks pass there. Both users can edit in `/opt/homelab-automation`, only `sean` can commit, and ansible-pull still runs afterward.

### 5. [ ] Emacs

- [x] Written 2026-12-30. `init.el` runs `claude-code` and `antigravity` through `agent-run`, and other agents, such as Kiro, as before. `machine-specific.el` is not needed.
- [x] On a machine without `agent-run`, agent-shell reports that it is missing and starts nothing.
- [x] Emacs refuses `fs/` and `terminal/` requests from those two, at the function that receives every request, and does not offer them file access. `agent-shell-text-file-capabilities` stays on, for the others.
- [x] ERT tests go through agent-shell's own functions, and fail when the protection is removed. Run them after an agent-shell update.
- [x] Both real harnesses tested as `dev-bot3246` in a separate Emacs on desktop25, instead of in the VM's graphical one.
- [x] Found: Antigravity's file tools create files that `sean` cannot edit. The `agent_user` role adds a hook that corrects that.
- [ ] Restart Emacs and use both harnesses in the graphical Emacs.

### 6. [ ] `claude` and `agy` in a terminal

- Aliases for `sean` in `dotfiles/bash/.bash_aliases` run both through the wrapper. `\claude` and `\agy` run the real command as `sean`. They have to be aliases: a backslash does not skip a function, checked 2026-12-30.
- In a directory that `dev-bot3246` cannot enter, the wrapper prints an error and does not start the harness. It already has that check.
- The wrapper needs a terminal mode. It passes plain pipes now, which suits agent-shell, but a harness in a terminal needs a real one. `systemd-run` has `--pty` for that. It also has to pass on `TERM` and `COLORTERM`. In terminal mode, `systemd-run --pty` must run in the foreground (not backgrounded with `&`, or TTY ownership, raw mode, `Ctrl-C`, and `SIGWINCH` break), and `SIGINT` must reach the interactive harness inside the PTY rather than triggering `stop()` to kill the whole service, while `HUP`/`TERM` (closing the terminal) still stop the transient service.
- Decided 2026-12-30: the aliases are defined only where `agent-run` exists. On a host without the agent user, such as odroidh3plus or the work machine, `claude` and `agy` keep running the real commands.

**Done when:** in a VM, both start as `dev-bot3246` in a project, and print the error in `/home/sean`. `\claude` runs as `sean`. Ctrl-C, resizing the window, and colors work, and closing the terminal leaves nothing running.

### 7. [ ] Move to it

- One workstation first. Use it for a while before the others.
- Copy the agent memory worth keeping. Claude Code keeps it by directory, so a new path starts empty.
- Update `AGENTS.md`, the skills that assume `sean`, and step 11 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md).

### Later, if wanted

- [ ] agent-kwin, so that the agent can use a browser and other graphical programs without `sean`'s logins. First test whether it works for a user without a graphical login.
- [ ] A key binding that starts agent-shell as `sean`, not in `auto` mode, or read-only queries of the running Emacs, if losing that access becomes a problem.
- [ ] SSH between hosts as `dev-bot3246`, so that an agent on one host can check the others, proposed 2026-12-30. An agent on desktop25 could not confirm a playbook run on desktop22 and x1carbon18. The user has the same limited access on every host, so a login gives an agent no more rights than it has on its own host. What it adds is reach: a confused agent could then damage `/srv/s` on every host, including work that is not pushed, not only on one. Before allowing it:
  - Only the workstations take part. Decided 2026-12-30: odroidh3plus does not get the user.
  - Consider which hosts may log in to which. Checking the workstations from one of them may be enough.
  - Each host has a key of its own, made on that host and readable only by the user, and the role installs the public keys and the known host keys. The user has no password, and stays without one.
  - Checks that need root, such as `btrbk list snapshots`, still have to be run by `sean`.
- [ ] More `*-bot3246` users.
