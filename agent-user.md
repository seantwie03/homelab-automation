# Agent user plan

Status, 2026-12-30: agreed in outline, and comes before `vm-centric-workflow.md`, which is paused. Nothing is built. Start with step 2. Step 1 does not block the others, and can wait until the agent user exists: until then, homelab work that needs a VM uses an agent running as `sean`.

Coding agents run as their own user, `dev-bot3246`, while Emacs stays `sean`. They then cannot read `sean`'s home directory, use `sudo`, or push to GitHub. This guards against a confused agent, not a malicious one. [`agent-user-spike.md`](agent-user-spike.md) has the test results, the wrapper script, the Emacs code, and the list of decisions.

**The workflow does not change.** The user and the agent work in `/opt/homelab-automation`, as today, and `h` works as it does now. The only difference is that agent-shell runs the agent as another user.

[`vm-centric-workflow.md`](vm-centric-workflow.md) is a separate plan, and is paused. Nothing here depends on it.

## The design

- **`dev-bot3246`** runs every harness used for development. It has a private home directory, no `sudo`, and no GitHub login. `sean` can run commands as it without a password. `ai-health-monitor` stays separate.
- **`/srv/s` and `/srv/u`** hold the source code and the org files, shared through a group for each, with ordinary Linux permissions. A later bot can be given one without the other.
- **`/opt/homelab-automation`** can be edited by `dev-bot3246`, as it can by `sean`. That is no worse than today, when agents run as `sean`. It does mean that the separate user does not protect against what is in this repository: dotfiles there are live for `sean`, and roles run as root once the user runs `h t` or commits them. Reviewing before `h t` and `h c` matters as much as it does now.
- **NFS shares** are mounted below a directory that only `sean` can enter, such as `/srv/nfs`.
- **The wrapper** starts an agent in a systemd service of its user, so that closing the agent-shell buffer stops everything the agent started.
- **Emacs** gets the wrapper and the refusal of file requests from `machine-specific.el`, which the role installs. `init.el` stays usable on a machine without any of this.
- **Harness configuration** for `dev-bot3246` is in the role, as `copy` and `template` tasks, not in `dotfiles/`.

## Steps

### 1. [ ] Find out how the agent can run test VMs

`kslauncher` uses the system's libvirt, and access to that is close to root access. Options, in the order to try them:

- **The agent's own libvirt session,** `qemu:///session`, which needs no special group. Its VMs belong to `dev-bot3246`. Networking differs, since a session cannot create a NAT network, so check SSH into the VM, internet access, and whether the home network can be kept out of reach. `kslauncher` would need to support it.
- **A small command that runs as another user,** which `dev-bot3246` may call for a fixed list of actions, such as start, revert, and apply. It needs care, because it acts on input from the agent.
- **No VM access.** The user starts VM tests, or an agent runs as `sean` for them.

**Done when:** as an unprivileged user, a VM can be created from a kickstart, reached over SSH, snapshotted, and reverted, or the option is ruled out with the reason written here.

### 2. [ ] Lock the NFS shares away

- The `network_storage` role uses `path` both for the export on the server and for the local mount point. Add a separate setting for the mount point, and create the locked directory above it.
- Remove the old entries for `/srv/tier1` and `/srv/tier2` from `/etc/fstab`, and the empty directories.
- On odroidh3plus, `/srv/tier1` and `/srv/tier2` are the real directories, and stay where they are.

**Done when:** with a stand-in NFS server, `sean` can mount and unmount a share without `sudo`, while another user can neither mount it nor see into it while `sean` has it mounted.

### 3. [ ] Shared directories

- Create `/srv/s` and `/srv/u` as btrfs subvolumes, setgid, with a group for each. GID 5568, which the spike used, belongs to `ai-health-monitor` on x1carbon18 and to `onepassword-mcp` on desktop25, where `ai-health-monitor` has 5569. Choose others that are free on every host. UID and GID 1500 are free on desktop25.
- Add both to btrbk.
- Set umask `002` for `sean`, for `dev-bot3246`, and for Syncthing's service. **Question:** which setting reaches shells, SSH sessions, and programs started from Plasma, Emacs included?
- Mark the repositories in `/srv/s` as safe in `/etc/gitconfig`, and make Git create new ones with group access.
- Move the org files on the workstations: change `syncthing_folders`, move the folder in Syncthing, and make `~/u` a link. odroidh3plus keeps its copy in `/srv/tier1/docs/org`. Move one host first, and keep a copy of the files until it has synced.
- Move projects from `~/s` when they are next worked on.

**Done when:** each user can edit, commit, and delete what the other made in both places, a file that arrives through Syncthing is writable by both, a change syncs both ways, and a btrbk snapshot contains `s` and `u`.

### 4. [ ] A role for the agent user

- Access to `/opt/homelab-automation`: the `ansible_pull` role gives the `wheel` group write access on every run. `dev-bot3246` must not join `wheel`, which grants `sudo`, so use a group that holds only `sean` and the agent user. Change that task, rather than adding a second one that undoes it. A host without the agent user must keep working.
- New files there have to stay writable by both users, whichever made them, `.git` included. Today they do not: the directories are not setgid, so `.git/index` belonged to `sean:sean` with mode `0644` on 2026-12-30, until the next run of that task. It needs setgid directories as well as the umask from step 3. Root's Git runs in ansible-pull have to keep working too.
- The user, its group memberships, lingering, the `sudo` rule, the wrapper, and a home directory that is a btrfs subvolume, so that btrbk leaves it out.
- The user's name is a variable, and nothing assumes that there is only one bot.
- Harness configuration, the Git identity, and the mise tools. Compare with the harness rules on the branch `vm-centric-workflow`, some of which the separate user makes unnecessary.
- The user signs in to each harness by hand, over SSH or in a terminal, once per host.

**Done when:** the playbook makes 0 changes on its second run in a VM, and the spike's isolation, stopping, Podman, and mise checks pass there. Both users can edit and commit in `/opt/homelab-automation`, and ansible-pull still runs afterward.

### 5. [ ] Emacs

- The role installs `machine-specific.el`, with the wrapper as `agent-shell-command-prefix` and the refusal of file requests. If a host already has that file, look at it first.
- agent-shell starts in a link's target, so that `~/u` works.
- ERT tests: a file request is refused, and `init.el` works without `machine-specific.el`. The first one matters most, since an update to agent-shell could remove the protection without a warning.

**Done when:** the tests pass in the Emacs container, and the manual checks from the spike pass in the VM's graphical Emacs.

### 6. [ ] Move to it

- One workstation first. Use it for a while before the others.
- Copy the agent memory worth keeping. Claude Code keeps it by directory, so a new path starts empty.
- Update `AGENTS.md`, the skills that assume `sean`, and step 11 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md).

### Later, if wanted

- [ ] agent-kwin, so that the agent can use a browser and other graphical programs without `sean`'s logins. First test whether it works for a user without a graphical login.
- [ ] A key binding that starts agent-shell as `sean`, not in `auto` mode, or read-only queries of the running Emacs, if losing that access becomes a problem.
- [ ] More `*-bot3246` users.
