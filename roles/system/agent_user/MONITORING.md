# Agent User - Monitoring

The settings are in the role's `defaults/main.yml` and the host playbook. In the commands below, `AGENT_USER` is `agent_user_name`.

## User And Groups

```sh
id AGENT_USER
loginctl show-user AGENT_USER -p Linger
systemctl is-active "user@$(id -u AGENT_USER).service"
stat -c '%a %U %n' /home/AGENT_USER
```

Expected: the user is in its own group, and in `libvirt` on a host that has that group, `Linger=yes`, the service is active, and the home directory has mode 700 and belongs to the agent user. Any other group, above all `wheel` or `networkshare`, undoes the isolation.

## Shared Directories

For each directory in `agent_user_shared_dirs`:

```sh
getfacl DIRECTORY
```

Expected: the ACL has `user:` and `default:user:` entries for the agent user, a `default:user:` entry for the playbook's user, all with `rwx` and no `#effective` comment, and `other::---`.

## Git Repositories

```sh
getfacl /opt/homelab-automation
getfacl /opt/homelab-automation/.git
getfacl /srv/s/PROJECT/.git
git config --system --get-all safe.directory
```

Expected: the first has `user:` and `default:user:` entries with `rwx` for the playbook's user and the agent user. The second has no entry for the agent user. The third has entries with `r-x` for it, once an agent has been started in that project. The last lists `/opt/homelab-automation` and each of `agent_user_git_dirs`, followed by `/*`.

## Claude Code And Antigravity

```sh
cd /srv/s
agent-run bash -c 'ls -l ~/.claude/CLAUDE.md ~/.claude/settings.json ~/.gemini/GEMINI.md ~/.gemini/antigravity-cli/settings.json ~/.gemini/config/hooks.json'
ls -l ~/.gemini/config/hooks.json ~/.config/emacs/agent-user.el
agent-run bash -c 'cd && mise ls --current'
```

Expected: all seven files exist (`~/.config/emacs/agent-user.el` is a symlink to `/opt/homelab-automation/dotfiles/emacs/agent-user.el`), and no tool is marked `(missing)`.

## Test VMs

On a host with the `libvirt` group:

```sh
cd /srv/s
agent-run kslauncher doctor
```

Expected: no line starts with `[FAIL]`. A warning about Cockpit is harmless. If `kslauncher` is missing, install it as "Test VMs" in the README describes.

## Agents That Were Left Running

```sh
sudo systemctl --user -M AGENT_USER@ list-units 'agent-run-*'
sudo find /var/lib/systemd/coredump -name "core.*.$(id -u AGENT_USER).*"
```

Expected: one service for each agent in use, and none when no agent is running. A core dump may hold an agent's logins. One from a program that the agent was testing is harmless, but `agent-run` should cause none when it stops an agent.

## Everything Together

As the playbook's user, not as root:

```sh
/opt/homelab-automation/roles/system/agent_user/scripts/check-agent-user.sh
```

Expected: `All checks passed.` It creates and removes temporary files in the shared directories, and commits only in temporary repositories.
