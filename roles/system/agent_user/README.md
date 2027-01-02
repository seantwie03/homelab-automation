# Agent User

This role creates a user that coding agents run as, `agent_user_name`, and gives it access to the directories that it shares with `user`, who starts the agents. An agent then cannot read `user`'s home directory, use `sudo`, or signal `user`'s processes. This guards against a confused agent, not a malicious one.

On a host with the `libvirt` group, the agent user is in it, so that agents can run test VMs. The role removes it from any other group. Groups such as `wheel` and `networkshare` would undo the isolation.

The `libvirt` group weakens the isolation too. It is close to root access, since whoever defines a VM can attach the host's disks or directories to it. The agent user's instructions forbid that, the `libvirt` role's hook does not start such a VM, the polkit rule of the same role lets only `user` define a storage pool, and both harnesses refuse the `virsh` commands that the hook cannot check. An agent that sets out to get around these still can. This role does not need the `libvirt` role, but when a playbook has both, `libvirt` has to come first, or the agent user joins the group only at the next run.

Agents get a new group only after the agent user's systemd manager restarts, by a reboot or by this command, which stops every running agent:

```sh
sudo systemctl restart "user@$(id -u AGENT_USER).service"
```

## Running a Command as the Agent User

```sh
agent-run COMMAND [ARGUMENT...]
```

`agent-run` runs the command in the current directory, with the agent user's login environment. It does not pass on the caller's environment variables, except `TERM` and `COLORTERM` in a terminal. In a directory that the agent user cannot enter, it prints an error and does not run the command.

If standard input and output are both a terminal, the command gets a terminal of its own, connected to the caller's, so Ctrl-C and resizing the window reach it. Otherwise, as in agent-shell or a pipeline, it gets the caller's input and output as they are. Pressing `^]` three times within a second disconnects from the terminal, which stops the command.

The command runs in a service of the agent user's systemd manager. Stopping `agent-run` stops that service, with everything the command started, also while the service is still starting. Plain `sudo` would leave those processes running, since `user` may not signal another user's processes. Lingering, which the role enables, keeps the systemd manager running although the agent user never logs in.

A command that ignores the request to stop is killed after 3 seconds. Fedora's default is to abort it, which would write its memory, logins included, to a core dump, so the role changes that for these services.

## Shared Directories

The `btrfs` role, which this role depends on, creates `/srv/s` and `/srv/u`, and snapshots them. This role only adds the ACLs. `user` owns each directory in `agent_user_shared_dirs`, the agent user has an ACL entry on it, and both have default entries that everything created inside inherits. So each can edit and delete what the other made, whatever their umask. Users other than these two have no access.

Two things take access away from the other user:

- **Setting a file's mode.** With an ACL, the mode's group bits limit every entry. After `chmod 644`, the other user can only read the file, and after `chmod 600`, not even that. A program that creates private files does the same, such as `mktemp`.
- **Moving files in.** `mv` and `cp -a` keep a file's old permissions, so it does not inherit any. Plain `cp -r` creates new files, which do.

This gives `user` and the agent user access again, to everything in `DIRECTORY`. Run it as root, since each user can only change files of their own:

```sh
sudo setfacl -R -m u:USER:rwX,u:AGENT_USER:rwX DIRECTORY
sudo setfacl -R -d -m u:USER:rwX,u:AGENT_USER:rwX DIRECTORY
```

Git refuses to work in a repository that another user owns, so the role lists the directories in `agent_user_git_dirs` as `safe.directory` in `/etc/gitconfig`. Git then runs the hooks and settings of any repository there, as whoever runs `git`.

## Git Repositories

The agent user edits files, and `user` reviews and commits them. So the agent user can read `.git` directories, but not write to them: `git status`, `diff`, and `log` work, and `git add`, `commit`, and `stash` do not.

- **In a project:** when `agent-run` starts in a repository that belongs to `user`, or in a directory inside it, it makes that repository's `.git` read-only for the agent user. It stays so from then on. A repository in which no agent has been started yet is still writable for one that goes there from another project. So that a mere `git status` there does not replace `.git/index` with a file of the agent user's, whose permissions `user` could not change, the role sets `GIT_OPTIONAL_LOCKS=0` for everything that `agent-run` starts.
- **In `/opt/homelab-automation`:** the role gives `user` and the agent user access to everything except `.git`. Root runs `git` there, so a hook that an agent added would run as root.

Two things remain possible. The agent user can commit in a repository that it creates or clones itself. It can also rename a `.git` directory and put another in its place, since it can write to the directory that holds it. This guards against a confused agent, not a malicious one.

## Claude Code and Antigravity

The role sets up both harnesses in the agent user's home directory:

- **Instructions for every project:** `~/.claude/CLAUDE.md` and `~/.gemini/GEMINI.md` have the same content, from `templates/instructions.md.j2`. It starts with `dotfiles/agents/AGENTS.md`, which `user`'s own harnesses read too. The rest is only for the agent user: what it cannot do, and to give `user` the command instead of looking for a way around it. A change to either source takes effect at the next playbook run.
- **Claude Code's settings:** `~/.claude/settings.json` makes auto mode the default, and runs the hook below. Claude Code only accepts that mode from a user's settings, not from a project's. Claude Code saves its own changes there, such as a theme, so the role writes the file only if it is missing. To get a change to `files/claude-settings.json`, delete the file and run the playbook.
- **Antigravity's settings:** `~/.gemini/antigravity-cli/settings.json` sets `agentMode` to `auto`, allows a few commands, grants sandbox access to mise and Emacs packages, and trusts `/opt/homelab-automation` and `/srv/u`. `agy` saves its own changes there, so the role writes the file only if it is missing. To get a change to the template, delete the file and run the playbook.

Before each shell command, both harnesses run `/usr/local/libexec/refuse-libvirt-commands`, from `files/refuse-libvirt-commands.py`, which has the list of `virsh` commands that it refuses: those that change a running VM's devices, which libvirt's hook does not see. It is a hook instead of permission rules, so that both harnesses share one list, and options such as `-c qemu:///system` do not get a command past it. It reads only the command's text, so a script that runs `virsh` gets past it. It ignores commands for `virsh` in a VM, over `ssh`. If the hook itself fails, the command runs. `user`'s own harnesses do not have it.

In auto mode, `agy` runs commands in a sandbox of its own, which has no network and shows only system directories and the project. The `read_file` and `write_file` rules in its settings expose mise's tools and state directory, and the Emacs package that `align-tables` needs (which the role pre-installs, since it cannot be downloaded inside the networkless sandbox). For the network, Podman, or libvirt, `agy` has to ask to run a command outside the sandbox, which auto mode decides on. The command then still runs as the agent user.

Antigravity's file tools create files with mode `640` and directories with `750`, which the other user could then only read. So the role gives `agy` a hook, in `~/.gemini/config/hooks.json` for both the agent user and `user`, that runs `/usr/local/libexec/antigravity-share-file` after each edit. It gives write access back to what `agy` created in the shared directories and `/opt/homelab-automation`. The role overwrites `~/.gemini/config/hooks.json` on each run. If the hook fails, `agy` carries on without a warning.

When you sign in, `agy` warns that it cannot unlock a keyring and falls back to a file. That is expected: the agent user has no desktop session.

The role also installs `markdown-mode` for `align-tables` and mise's tools for the agent user, in the versions that the `nodejs` and `python` roles pin for every user, and symlinks `~/.config/emacs/agent-user.el` to `dotfiles/emacs/agent-user.el` for `user`. That file adds `Antigravity (dev-bot)` and `Claude (dev-bot)` entries at the top of Emacs's `agent-shell` picker that run through `agent-run` in auto mode with Emacs file and terminal requests refused, while leaving the default `agent-shell` entries running as `user`. This role depends on `emacs`, `nodejs`, and `python`.

In a terminal, aliases in `dotfiles/bash/.bash_aliases` run `claude` and `agy` through `agent-run`, on hosts that have it. `\claude` and `\agy` run them as `user`. An agent that runs as the agent user cannot read `user`'s clipboard, so text can be pasted, but images cannot.

You sign in to each harness once, by hand. The agent user has its own logins; do not copy yours.

## Graphical Programs

On a graphical host, the role installs [agent-kwin](https://github.com/isac322/agent-kwin), with which an agent starts a virtual KWin desktop, runs a browser or another program in it, finds buttons and text by name, clicks, types, and takes screenshots. The desktop is not shown anywhere, and needs no graphical login. The agent uses the command, which both harnesses can, instead of agent-kwin's MCP server, whose 29 tools would take up context in every session. The instructions for every project say how to start.

agent-kwin is no sandbox: programs run with the agent user's access. That is what makes it usable here, since the agent user's browser has none of `user`'s logins or cookies. Do not sign in to an account there that an agent should not use.

Fedora's SELinux policy does not let the virtual desktop start the accessibility service, so the role sets `AGENT_KWIN_ATSPI_DIRECT_START` for everything that `agent-run` starts. Without it, screenshots work, but finding things by name does not.

The instructions have agents start Chrome with `--password-store=basic`. On a host with GNOME Keyring, Chrome otherwise asks for a password for a new keyring, and pages stay at "Loading…" behind that prompt. Chrome then protects the cookies and passwords in its profile only with file permissions, which is enough while agents do not sign in to accounts.

To update it, take the new version's checksum from `SHA256SUMS` of the [release](https://github.com/isac322/agent-kwin/releases), and change both in `vars/main.yml`.

## Test VMs

`vms/vm-test.py` needs [`kslauncher`](https://github.com/seantwie03/kslauncher), which no role installs, since it still changes often. Install it once per host, for each of the two users, from a clone that both can edit. As `user`:

```sh
git clone git@github.com:seantwie03/kslauncher.git /srv/s/kslauncher
cd /srv/s/kslauncher
uv tool install --editable . --force
agent-run uv tool install --editable . --force
```

A change in the clone then takes effect at once, for both users. So review what an agent changed there before you run `kslauncher`, since it runs as you. Repeat the last two commands if `kslauncher` stops working after an upgrade to a new Python version.

The agent user has its own SSH key for the VMs, which [`vm-test.py`](../../../vms/README.md) adds to a VM, with `kslauncher setup-ssh`, when it is missing.

## Snapshots

The agent user's home directory is a btrfs subvolume, so btrbk's snapshots of `/home` leave it out.

## Checking It

```sh
roles/system/agent_user/scripts/check-agent-user.sh
```

It takes about 20 seconds. `h test` checks only that the agent user is refused the user's home directory, `sudo`, and this repository's `.git`.

Run it as `user`, not as root. It tests, through `agent-run`, what the agent user can and cannot do: the isolation, editing and committing each other's files, running in a terminal, graphical programs, and stopping. Where something has to be refused, it also checks the reason, so that a missing program does not count. It also checks that libvirt's hook refuses a VM, and that the harnesses' hook refuses a `virsh` command, and that only `user` can define a storage pool. Without `kslauncher`, it prints a warning with the command that installs it. It skips libvirt, `/srv/nfs`, and X11 on a host without them. It works in temporary directories, which it removes, and exits with an error if a check fails.

## Role Variables

- `user`: The user who starts agents.
- `agent_user_name`: The agent user's name.
- `agent_user_uid`: Its UID.
- `agent_user_shared_dirs`: The directories that `user` and the agent user both edit. The role fails if one does not exist, so change a path here and in the `btrfs` role's `btrfs_subvolumes` together.
- `agent_user_git_dirs`: The directories whose repositories Git accepts, whoever owns them.

The root file system must be btrfs. The `ansible.posix` and `community.general` collections must be available.

## Removing the Agent User

Remove the role from the host's playbook first, or the next run creates the user again. The user's home directory is a subvolume, and may hold work and logins, so look through it too.

Stop the user's processes. Then, while its name still exists, give its files in the shared directories to `user`, and remove its ACL entries. Both record only the UID, so a later user with the same one would get the access. `DIRECTORY...` is each of `agent_user_shared_dirs`, and `/opt/homelab-automation`:

```sh
sudo loginctl disable-linger AGENT_USER
sudo loginctl terminate-user AGENT_USER
sudo find DIRECTORY... -user AGENT_USER -exec chown -h USER: {} +
sudo setfacl -R -P -n -x u:AGENT_USER,d:u:AGENT_USER DIRECTORY...
```

Remove the user, and what the role installed for it:

```sh
sudo userdel --remove AGENT_USER
sudo rm /etc/sudoers.d/agent-user /usr/local/bin/agent-run /usr/local/libexec/{antigravity-share-file,refuse-libvirt-commands}
sudo rm -r /etc/systemd/user/agent-run-.service.d /usr/local/lib/agent-kwin /usr/local/bin/agent-kwin
sudo sed -i '/BEGIN ANSIBLE MANAGED BLOCK agent_user$/,/END ANSIBLE MANAGED BLOCK agent_user$/d' /etc/gitconfig
```

As `user`, delete `~/.gemini/config/hooks.json`, which runs the removed script, and `~/.config/emacs/agent-user.el`, which adds the `(dev-bot)` entries to Emacs's `agent-shell` picker.
