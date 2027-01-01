# Agent user plan

Status, 2026-12-30: agreed in outline, and comes before `vm-centric-workflow.md`, which is paused. Step 2 is done on all three workstations. The first part of step 3, the `agent_user` role, and the org files' move to `/srv/u` are done on all three workstations. Projects move to `/srv/s` as they are worked on. Steps 4 and 5 are done on all three workstations. Step 1 is in progress, and has four parts: part 1, the roles, is done on desktop22 2026-12-31, part 2, SSH keys in `kslauncher`, is done 2026-12-31, and so is part 3, the VMs. The other two workstations follow in part 4.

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
- **Emacs** loads `~/.config/emacs/agent-user.el` if present, which the `agent_user` role symlinks from `dotfiles/emacs/agent-user.el`. That file adds `Antigravity (dev-bot)` and `Claude (dev-bot)` entries at the top of the `agent-shell` picker that run through `agent-run` in `auto` mode, while leaving the default `Antigravity`, `Claude`, and other agents (such as Kiro on the work machine) running as the current user with their default settings .
- **VMs** are shared: `sean` and `dev-bot3246` can work on the same one. They are for teaching and testing, and nothing in them has to be protected from the agent.
- **`agent-run`** is the wrapper's name. The `agent_user` role installs it, and its [README](roles/system/agent_user/README.md) describes it.
- **Harness configuration** for `dev-bot3246` is in the role, as `copy` and `template` tasks, not in `dotfiles/`.

## Steps

### 1. [ ] Let the agent run test VMs

Both users have to be able to work on the same VM, so the VMs stay in the system's libvirt, where `kslauncher` creates them now. The VMs' contents need no protection from the agent, and can be recreated. The host does: whoever can define a VM in the system's libvirt can attach any file or disk of the host to it, `sean`'s home directory included, which gets around the agent user.

`dev-bot3246` is in the `libvirt` group, a written rule says what it may not use libvirt for, and a libvirt hook and polkit refuse what reaches into the host. This guards against a confused agent, as the rest of the plan does. The group is close to root access, so an agent that sets out to get around these still can.

Decided 2026-12-31:

- Homelab work happens on every workstation, so each of them gets this. odroidh3plus does not.
- The `libvirt` role does not know the agent user, and the `agent_user` role does not need `libvirt`: an agent can also work with containers only. In a playbook that has both, `libvirt` comes first.
- No role installs `kslauncher` while it still changes often. Both users run it from one clone, `/srv/s/kslauncher`. So `sean` runs what an agent changed there, and has to review it first.

#### Part 1: the roles

- [x] **The group.** If the `libvirt` group exists, the `agent_user` role adds `dev-bot3246` to it. It removes the user from every other group. Its systemd manager keeps its old groups until it restarts, so each host needs a reboot, or a restart of that manager, once. Done on desktop22.
- [x] **The rule,** in `templates/instructions.md.j2` of the `agent_user` role, where the group exists.
- [x] **The hook,** `/etc/libvirt/hooks/qemu`, from the `libvirt` role. libvirt gives it a VM's whole definition before the VM starts, whichever tool made the definition, and does not start the VM if the script fails. It applies to `sean`'s VMs too. The role's README lists what it refuses, such as a disk outside `/var/lib/libvirt/images`, a shared host directory, or a host device.
- [x] **Storage pools, through polkit,** from the `libvirt` role. A pool can read and write host files without a VM, so only the role's `user` can define, change, or delete one. Others in the `libvirt` group can use the existing pools. libvirt's storage daemon has its own settings, so this does not affect VMs and snapshots. The role also defines the `boot-scratch` pool, since `virt-install --location`, and so `kslauncher create`, defines it when it is missing.
- [x] **The harnesses' hook,** `refuse-libvirt-commands`, from the `agent_user` role. Claude Code and Antigravity run it before each shell command. It refuses the `virsh` commands that change a running VM's devices, which libvirt's hook does not see.
- [x] **The check script and the READMEs.** If `kslauncher` is missing, the script warns and prints the command that installs it. If not, it runs `kslauncher doctor`.
- [x] Apply it on desktop22: the playbook twice, then `check-agent-user.sh`. Done 2026-12-31.

What these do not cover: a script, or libvirt's Python bindings, that attaches a device to a running VM.

#### Part 2: SSH keys, in `kslauncher`

`dev-bot3246` cannot read `sean`'s keys, and a VM has only the key of the user who created it. For now, `vm-test.py` installs the caller's key with the VM-only password. `kslauncher` replaces that, through the guest agent: `virsh set-user-sshkeys` asks `qemu-guest-agent`, a service in the VM, to add a key to a user's `authorized_keys`, without a password or the network. Tried in `x1carbon18-kde-vm` 2026-12-31: SELinux in the VM refuses it until the boolean `virt_qemu_ga_manage_ssh` is on, and then it works for `sean` and `root`.

- [x] **First, test** that the boolean stays on when a Kickstart's `%post` sets it during an installation. It does, tested 2026-12-31 in throwaway VMs, so no first-boot service is needed. But the boolean is not enough in Fedora 45 as released: its `selinux-policy` 45.23 refuses the agent anyway, and 45.35 from the updates repository works. The Kickstarts here install from that repository.
- [x] **`create`:** for a VM with `ssh_key` and `ssh_users`, `kslauncher` appends to the staged Kickstart the key for each of `ssh_users`, the `qemu-guest-agent` package, and the boolean. The user's Kickstart then needs nothing for the key. Checked with pykickstart 2026-12-31: both Kickstarts here still parse with these sections appended. `kslauncher render` shows them. For a VM that exists, `create` does what it does now. As written, the sections add the key in a `%post` that runs last, instead of with `sshkey` lines, so users that the Kickstart's own `%post` creates get it too. Decided 2026-12-31: they do not install or enable the SSH server, which stays visible in the Kickstart.
- [x] **`kslauncher setup-ssh [VM ...] [--fleet FLEET]`,** a new command that gives the caller access to existing VMs, and can be repeated:
  1. It creates the caller's key and SSH configuration if they are missing.
  2. It tries to log in as each of `ssh_users`, and removes the VM's old host key from the caller's `known_hosts` if the login shows that the VM was rebuilt.
  3. Where the login fails, it adds the key through the guest agent, and logs in again to check.
- [x] **When `setup-ssh` cannot do that:**
  - The VM is shut off: it does step 1, says to start the VM, and fails.
  - The agent is missing, or SELinux refuses: it names the cause and prints the command to run in the VM. Not checked yet: whether RHEL restricts what the agent accepts.
  - `ssh_key` or `ssh_users` is not set: it changes nothing and prints the lines to add. It does not write to the TOML file, which would need another dependency to keep comments, and a guess between `[defaults]` and one VM.
- [x] `start` stays as it is. After a revert to a snapshot from before a user's key was added, that user runs `setup-ssh` again. Running it as both users before the first snapshot avoids that.
- [x] Tested 2026-12-31 with a new Fedora 45 VM, whose Kickstart had nothing for SSH: its creator can log in at once, and `setup-ssh` gives access to a caller with another key, also with an old host key and without `~/.ssh` in the VM. `sean` using it on a VM that `dev-bot3246` created is left for part 3, and so is an installation without the SSH server lines, which `kslauncher` still added in this test.

#### Part 3: the VMs

- [x] `vm-test.py` runs `start --wait` and then `setup-ssh`, instead of installing the key itself. Remove its password code, and `user_password` from `vms/kslauncher.toml`. Remove the `sshkey` lines from the Kickstarts. `setup-ssh` does nothing for the VM's creator, who has access from the installation, but `vm-test.py` does not know who that is.
- [x] Create `desktop25-kde-vm` as `dev-bot3246`, which tests part 2, and apply its playbook. It replaces `x1carbon18-kde-vm`, which `sean` removed 2026-12-31. The second run makes 0 changes, `sean` got access with `setup-ssh`, and the `playbook-applied` snapshot has both users' keys.
- [x] The same for `odroidh3plus-retroarch-vm`, at the same time. Its playbook had never run on a new system, and the `retrogaming` role needed several fixes. Since 2026-12-31, it passes from the `bootstrapped` snapshot, the second run makes 0 changes, and ES-DE starts after a reboot. The VM needs empty stand-ins for the data in `/srv/tier1` and `/srv/tier2`, which `vm-test.py bootstrap` creates. `sean` has access, and the `playbook-applied` snapshot has both users' keys.
- [x] Found while starting VMs: SELinux logged a denial each time libvirt ran part 1's hook, and the desktop flashed an alert. The `libvirt` role now gives the hook the type `bin_t`. Tested in `desktop25-kde-vm`, also with `virtqemud_t` enforcing, where the old type stops every VM from starting. Applied on desktop22 2026-12-31.

#### Part 4: the other workstations

On desktop25 and x1carbon18:

- [ ] Look for VMs that the hook would refuse, with a disk or ISO outside `/var/lib/libvirt/images`, such as in `/var/lib/libvirt/isos`.
- [ ] Apply the playbook twice, and restart the agent user's systemd manager.
- [ ] Clone `kslauncher` into `/srv/s`, and install it for both users, as the `agent_user` role's README describes. Run the check script.
- [ ] Create a VM.

Later, once `kslauncher` changes less: publish releases from CI, and install them with `pinned_install`.

Rejected:

- **Limited access to VMs through polkit.** Creating, reverting, and deleting snapshots all need one permission, `domain.snapshot`. Creating one can also redefine it, with a whole VM definition in its XML, and reverting to it then makes that the VM's definition. Polkit does not see the XML. Found in the source of libvirt 12.0.0, not tried.
- **A restricted `kslauncher`,** which the agent runs as a third user through `sudo`. It would protect more, but is too complicated for the goal.
- **Denying commands only,** without libvirt's hook. Too many commands can define a VM, and the command does not show what is in the XML or in a script.

**Done when:** `sean` and `dev-bot3246` can both reach the same VM over SSH, start, snapshot, and revert it, and `vm-test.py apply` works as `dev-bot3246`. The hook lets the VMs in `vms/kslauncher.toml` start, and refuses one with a host disk, a shared directory, or a host device, also when that definition comes from a reverted snapshot.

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

### 4. [x] The rest of the agent user's setup

Part 1, access to `/opt/homelab-automation` and Git:

- [x] Written and tested in `x1carbon18-kde-vm` 2026-12-30. `dev-bot3246` can edit everything in `/opt/homelab-automation` except `.git`, through an ACL. It still works after root's `git` adds files there and after the `ansible_pull` role's task "wheel group can edit".
- [x] Decided 2026-12-30: `dev-bot3246` never commits, so `.git` is read-only for it, here and in `/srv/s`. In a project, `agent-run` sees to that when it starts there, since a nightly run would be too late for a new repository. This also keeps an agent from adding a Git hook that root would run. The agent user can still rename a `.git` directory and put another in its place, so this guards only against confusion.
- [x] `/etc/gitconfig` marks `/opt/homelab-automation` as safe for every user, by the `ansible_pull` role.
- [x] Run it on the three workstations, with the check script. Done 2026-12-30, together with part 2, below.

Part 2, the harnesses:

- [x] Written 2026-12-30: instructions, harness settings, and mise tools for `dev-bot3246`, and `align-tables` in `/usr/local/bin`. A new install in `x1carbon18-kde-vm` makes 0 changes on its second run, and the check script passes.
- [x] Decided 2026-12-30: no permission rules in this repository. `.claude/settings.json` and `dotfiles/antigravity` are deleted, and the hook and block list on the branch `vm-centric-workflow` are left out. The separate user, the read-only `.git`, and auto mode take their place. The branch's ground rules are in `AGENTS.md`.
- [x] No Git identity, since the agent does not commit.
- [x] Antigravity tested as `dev-bot3246` on desktop25 2026-12-30, instead of in the VM: the login is stored in a file, since the bot has no unlocked keyring, and lasts. Its `auto` mode works, reads the bot's `GEMINI.md`, and can run a command outside its sandbox when it needs the network.
- [x] Tested on desktop25 2026-12-30: Claude Code works in `auto` mode as `dev-bot3246` and reads its instructions. In Antigravity's sandbox, `uv`, `node`, and `align-tables` work. mise warns there that it cannot write to `~/.local/state/mise`, which is harmless. Podman does not work in that sandbox, and trying causes an SELinux denial (`nnp_transition`), also harmless; `agy` has to run it outside the sandbox.
- [x] Run it on the three workstations, with the check script, and sign in to each harness by hand. Done 2026-12-30, with these steps on each host:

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

### 5. [x] Emacs

- [x] Written 2026-12-30, updated 2026-12-31. `init.el` keeps the default `agent-shell` entries running as the current user with their default settings, and loads `~/.config/emacs/agent-user.el` (before `machine-specific.el`) when present. The `agent_user` role symlinks `dotfiles/emacs/agent-user.el` there on workstations, adding `Antigravity (dev-bot)` and `Claude (dev-bot)` at the top of the `agent-shell` picker in `auto` mode through `agent-run`. Hosts without `agent_user` (such as `odroidh3plus` and the work machine) need no `machine-specific.el` override.
- [x] On a machine with `agent-user.el` but without `agent-run`, starting a `(dev-bot)` entry reports that `agent-run` is missing and starts nothing.
- [x] Emacs refuses `fs/` and `terminal/` requests from the `(dev-bot)` entries at the function that receives every request, and does not offer them file access. `agent-shell-text-file-capabilities` stays on, for the default entries and other agents.
- [x] ERT tests in `dotfiles/emacs/tests/init-test.el` and `dotfiles/emacs/tests/agent-user-test.el` go through `agent-shell`'s own functions and resolved configs, and fail when the protection is removed. Run them after an `agent-shell` update.
- [x] Both real harnesses tested as `dev-bot3246` in a separate Emacs on desktop25, instead of in the VM's graphical one.
- [x] Found: Antigravity's file tools create files that `sean` cannot edit. The `agent_user` role adds a hook that corrects that.
- [x] Restart Emacs and use both harnesses in the graphical Emacs. Done on all three workstations 2026-12-30.

### 6. [ ] `claude` and `agy` in a terminal

- [x] Aliases for `sean` in `dotfiles/bash/.bash_aliases` run both through the wrapper. `\claude` and `\agy` run the real command as `sean`. They have to be aliases: a backslash does not skip a function, checked 2026-12-30.
- [x] In a directory that `dev-bot3246` cannot enter, the wrapper prints an error and does not start the harness.
- [x] The wrapper has a terminal mode, which it uses when standard input and output are a terminal. It uses `systemd-run --pty`, and passes on `TERM` and `COLORTERM`. Found 2026-12-31: `systemd-run --pty` also works in the background of a script, since it stays in the terminal's foreground process group. So both modes share the same code for stopping, and a `TERM` to the wrapper takes effect at once.
- [x] Decided 2026-12-30: the aliases are defined only where `agent-run` exists. On a host without the agent user, such as odroidh3plus or the work machine, `claude` and `agy` keep running the real commands.
- [x] Tested in `desktop25-kde-vm` 2026-12-31, with everything under "Done when", and the check script has new checks for the terminal. Both harnesses were tested up to their first screen, since nobody is signed in there.
- [ ] Apply it on the three workstations, and use both harnesses in Kitty.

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
