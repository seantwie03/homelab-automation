# Agent User

This role creates a user that coding agents run as, `agent_user_name`, and gives it access to the directories that it shares with `user`, who starts the agents. An agent then cannot read `user`'s home directory, use `sudo`, or signal `user`'s processes. This guards against a confused agent, not a malicious one.

The agent user gets no groups beyond its own, and the role removes any it finds. Groups such as `wheel`, `libvirt`, and `networkshare` would undo the isolation.

## Running a Command as the Agent User

```sh
agent-run COMMAND [ARGUMENT...]
```

`agent-run` runs the command in the current directory, with the agent user's login environment, and passes standard input and output through as pipes. It does not provide a terminal, and does not pass on the caller's environment variables. In a directory that the agent user cannot enter, it prints an error and does not run the command.

The command runs in a service of the agent user's systemd manager. Stopping `agent-run` stops that service, with everything the command started. Plain `sudo` would leave those processes running, since `user` may not signal another user's processes. Lingering, which the role enables, keeps the systemd manager running although the agent user never logs in.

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

- **In a project:** when `agent-run` starts in a repository that belongs to `user`, or in a directory inside it, it makes that repository's `.git` read-only for the agent user. It stays so from then on. A repository in which no agent has been started yet is still writable for one that goes there from another project.
- **In `/opt/homelab-automation`:** the role gives `user` and the agent user access to everything except `.git`. Root runs `git` there, so a hook that an agent added would run as root.

Two things remain possible. The agent user can commit in a repository that it creates or clones itself. It can also rename a `.git` directory and put another in its place, since it can write to the directory that holds it. This guards against a confused agent, not a malicious one.

## Claude Code and Antigravity

The role sets up both harnesses in the agent user's home directory:

- **Instructions for every project:** `~/.claude/CLAUDE.md` and `~/.gemini/GEMINI.md` have the same content, from `templates/instructions.md.j2`. It starts with `dotfiles/agents/AGENTS.md`, which `user`'s own harnesses read too. The rest is only for the agent user: what it cannot do, and to give `user` the command instead of looking for a way around it. A change to either source takes effect at the next playbook run.
- **Claude Code's settings:** `~/.claude/settings.json` makes auto mode the default. Claude Code only accepts that from a user's settings, not from a project's. The role overwrites changes to this file.
- **Antigravity's settings:** `~/.gemini/antigravity-cli/settings.json` allows a few commands and trusts `/opt/homelab-automation`. `agy` saves its own changes there, so the role writes the file only if it is missing. To get a change to the template, delete the file and run the playbook.

In auto mode, `agy` runs commands in a sandbox of its own, which has no network and shows only system directories and the project. The `read_file` rules in its settings add mise's tools, and the Emacs package that `align-tables` needs. For the network, or for Podman, `agy` has to ask to run a command outside the sandbox, which auto mode decides on. The command then still runs as the agent user.

When you sign in, `agy` warns that it cannot unlock a keyring and falls back to a file. That is expected: the agent user has no desktop session.

The role also installs mise's tools for the agent user, in the versions that the `nodejs` and `python` roles pin for every user. This role depends on both.

You sign in to each harness once, by hand. The agent user has its own logins; do not copy yours.

## Snapshots

The agent user's home directory is a btrfs subvolume, so btrbk's snapshots of `/home` leave it out.

## Checking It

```sh
roles/system/agent_user/scripts/check-agent-user.sh
```

Run it as `user`, not as root. It tests, through `agent-run`, what the agent user can and cannot do: the isolation, editing and committing each other's files, and stopping. It works in temporary directories, which it removes, and exits with an error if a check fails.

## Role Variables

- `user`: The user who starts agents.
- `agent_user_name`: The agent user's name.
- `agent_user_uid`: Its UID.
- `agent_user_shared_dirs`: The directories that `user` and the agent user both edit. The role fails if one does not exist, so change a path here and in the `btrfs` role's `btrfs_subvolumes` together.
- `agent_user_git_dirs`: The directories whose repositories Git accepts, whoever owns them.

The root file system must be btrfs. The `ansible.posix` and `community.general` collections must be available.

## Removing the Agent User

Its home directory is a subvolume, and may hold work and logins, so look through it first:

```sh
sudo loginctl disable-linger AGENT_USER
sudo loginctl terminate-user AGENT_USER
sudo userdel --remove AGENT_USER
sudo rm /etc/sudoers.d/agent-user
```
