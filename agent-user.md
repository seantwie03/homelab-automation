# Agent user plan

Status, 2026-12-30: agreed in outline, and comes before `vm-centric-workflow.md`, which is paused. Step 2 is done on desktop25, and the other two workstations apply it at their next ansible-pull run. Step 3 is next. Step 1 does not block the others, and can wait until the agent user exists: until then, homelab work that needs a VM uses an agent running as `sean`.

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
- **Harness configuration** for `dev-bot3246` is in the role, as `copy` and `template` tasks, not in `dotfiles/`.

## Steps

### 1. [ ] Find out how the agent can run test VMs

Both users have to be able to work on the same VM, so the VMs stay in the system's libvirt, where `kslauncher` creates them now. The VMs' contents need no protection from the agent. The host does: whoever can define a VM in the system's libvirt can attach any file or disk of the host to it, `sean`'s home directory included, which gets around the agent user.

Options, in the order to try them:

- **Limited access through polkit.** libvirt can check each action separately. `dev-bot3246` may list, start, stop, snapshot, and revert existing VMs, but not define or change one. `sean` creates VMs. Check that `sean` and `kslauncher` are not affected, and that no allowed action, such as restoring a snapshot's definition, is a way around the limit.
- **The `libvirt` group,** as `sean` has. This is the simplest, and the agent can create VMs too. The cost is the one above: it takes deliberate steps, so a confused agent is unlikely to do it, but nothing prevents it.

Either way, `dev-bot3246` cannot use `kslauncher`'s SSH keys, which are in `sean`'s home directory. The kickstart gives `sean` in the VM a weak password, such as `changeit`, and the agent uses it to install a key of its own. Set it only for the VMs: the same kickstart template also installs real hosts, from `vms/hardware/kslauncher.toml`.

**Done when:** `sean` and `dev-bot3246` can both reach the same VM over SSH, start, snapshot, and revert it, and `vm-test.py apply` works as `dev-bot3246`. With polkit, also: `dev-bot3246` cannot define a VM or attach a disk.

### 2. [ ] Lock the NFS shares away

- [x] The `network_storage` role mounts the shares in `/srv/nfs`, which only root and the `networkshare` group can enter. The role adds `sean` to the group, and `dev-bot3246` must not join it. Written and tested in `x1carbon18-kde-vm` 2026-12-30, with a stand-in NFS server. In the old layout, another user could mount a share, read it, and write to it. Now that user can do none of these, except run `mount`, which the `user` option allows, without being able to see into the share.
- [x] Temporary `pre_tasks` in the three workstations' playbooks unmount `/srv/tier1` and `/srv/tier2`, and remove their entries and empty directories.
- [x] Done on desktop25 2026-12-30: both shares mount and unmount in the new place, and its `pre_tasks` are deleted.
- [ ] The same on desktop22 and x1carbon18: run the playbook, then delete its `pre_tasks`. On odroidh3plus, `/srv/tier1` and `/srv/tier2` are the real directories, and stay where they are.

### 3. [ ] Shared directories

- Create `/srv/s` and `/srv/u` as btrfs subvolumes that belong to `sean`.
- Give `dev-bot3246` access with an ACL, and with a default ACL that new files inherit. The default ACL names `sean` too, so that `sean` can write to files that the agent creates. The spike tested an ACL for a group, with the usual umask; one for a user works the same way, but repeat the Git and Claude Code tests with it.
- A program that sets a file's mode itself can take the agent's access away: `chmod 644` leaves an ACL entry that is only good for reading, checked 2026-12-30. Syncthing does that unless its "Ignore Permissions" option is on for the folder, so turn it on for `/srv/u`.
- Mark the repositories in `/srv/s` as safe in `/etc/gitconfig`, since Git refuses to work in one that another user owns.
- Take few btrbk snapshots of the two: 2 hourly and 2 daily. odroidh3plus has snapshots of the org files, and GitHub has the source code. They cover only work that has not been synced or pushed. The btrbk template sets retention for each volume, so it needs a setting for each subvolume, which btrbk supports.
- Move the org files on the workstations: change `syncthing_folders`, and move the folder in Syncthing. odroidh3plus keeps its copy in `/srv/tier1/docs/org`. Move one host first, and keep a copy of the files until it has synced.
- Set `org-directory` in `init.el` to the first of these that exists: `/srv/u`, on the homelab's workstations; `~/u/org`, on the work machine, which sets it in `machine-specific.el` now; and `~/u`, for a host whose files have not moved yet. Look for other uses of `~/u`, such as in the `syncthing` role's documentation.
- Move projects from `~/s` when they are next worked on.

**Done when:** each user can edit, commit, and delete what the other made in both places, a file that arrives through Syncthing is writable by both, a change syncs both ways, and btrbk keeps the few snapshots intended.

### 4. [ ] A role for the agent user

- Access to `/opt/homelab-automation`, with an ACL as in step 3. The `ansible_pull` role's task "wheel group can edit" can stay as it is: a test on 2026-12-30 with its `chmod` kept the ACL entry working. `dev-bot3246` must not join `wheel`, which grants `sudo`.
- The ACL has to cover `.git`, and files that root creates there in ansible-pull.
- The user, lingering, the `sudo` rule, the wrapper, and a home directory that is a btrfs subvolume, so that btrbk leaves it out.
- The user's name is a variable, and nothing assumes that there is only one bot.
- Harness configuration, the Git identity, and the mise tools. Compare with the harness rules on the branch `vm-centric-workflow`, some of which the separate user makes unnecessary.
- The user signs in to each harness by hand, over SSH or in a terminal, once per host.

**Done when:** the playbook makes 0 changes on its second run in a VM, and the spike's isolation, stopping, Podman, and mise checks pass there. Both users can edit and commit in `/opt/homelab-automation`, and ansible-pull still runs afterward.

### 5. [ ] Emacs

- `agent-shell-command-prefix` in `init.el` is a function that returns the wrapper for the harnesses `claude-code` and `antigravity`, and nothing for others, such as Kiro. `machine-specific.el` is not needed.
- On a machine without the wrapper, starting one of those two is an error, not a reason to run it as `sean` without saying so.
- Emacs refuses file requests from sessions that use the wrapper. Other harnesses keep the feature. `agent-shell-text-file-capabilities` applies to every harness, so check whether it can be set for one buffer before the agent starts.
- ERT tests: a file request from a Claude Code or Antigravity session is refused, one from Kiro is not, and only the first two use the wrapper. The first matters most, since an update to agent-shell could remove the protection without a warning.

**Done when:** the tests pass in the Emacs container, and the manual checks from the spike pass in the VM's graphical Emacs.

### 6. [ ] `claude` and `agy` in a terminal

- Aliases for `sean` in `dotfiles/bash/.bash_aliases` run both through the wrapper. `\claude` and `\agy` run the real command as `sean`. They have to be aliases: a backslash does not skip a function, checked 2026-12-30.
- In a directory that `dev-bot3246` cannot enter, the wrapper prints an error and does not start the harness. It already has that check.
- The wrapper needs a terminal mode. It passes plain pipes now, which suits agent-shell, but a harness in a terminal needs a real one. `systemd-run` has `--pty` for that. It also has to pass on `TERM` and `COLORTERM`.
- **Question:** what do the aliases do on a host without the agent user, such as odroidh3plus or the work machine? Defining them only where the wrapper exists keeps the commands working there.

**Done when:** in a VM, both start as `dev-bot3246` in a project, and print the error in `/home/sean`. `\claude` runs as `sean`. Ctrl-C, resizing the window, and colors work, and closing the terminal leaves nothing running.

### 7. [ ] Move to it

- One workstation first. Use it for a while before the others.
- Copy the agent memory worth keeping. Claude Code keeps it by directory, so a new path starts empty.
- Update `AGENTS.md`, the skills that assume `sean`, and step 11 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md).

### Later, if wanted

- [ ] agent-kwin, so that the agent can use a browser and other graphical programs without `sean`'s logins. First test whether it works for a user without a graphical login.
- [ ] A key binding that starts agent-shell as `sean`, not in `auto` mode, or read-only queries of the running Emacs, if losing that access becomes a problem.
- [ ] More `*-bot3246` users.
