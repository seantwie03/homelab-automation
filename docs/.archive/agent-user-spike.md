# Spike: running agents as their own user from agent-shell

Tested 2026-12-30 in `x1carbon18-kde-vm`, set up by hand from the `playbook-applied` snapshot with the current playbook applied. No role was written, and nothing was changed on a real host. Versions: agent-shell 20261227.1926, acp 20261211.602, `claude-agent-acp` 0.120.1, `agy` 1.6.6.

## Result

It works. Emacs stays `sean`, and only the agent's process runs as another user, through `agent-shell-command-prefix`. It needs a small wrapper script, a change to Emacs that refuses the agent's file requests, and shared checkouts outside `/home/sean`.

It protects `sean`'s home directory, keys, and `sudo` from a confused agent. It does not contain a malicious one: see "What it does not protect".

The first tests used a fake local API in place of the model, with the real agent-shell, adapter, and Claude Code tools. The user then repeated the main ones by hand in the VM's graphical Emacs, signed in to Claude, and all of them passed.

## What was tested

- **Isolation:** the agent cannot read `/home/sean` or `/run/user/1000`, use `sudo`, signal `sean`'s processes, or write to `/opt/homelab-automation`.
- **Shared checkouts:** in clones made by either user, both could edit, delete, commit, stash, rebase, and run `git gc` on each other's work. Emacs saves files that the agent owns.
- **agent-shell with Claude:** the session, permission requests, diffs, and resuming a session work. The agent can read a file that `sean` puts in `.agent-shell/screenshots/`.
- **Tools:** Node.js and `uv` run through mise after `mise install` as the agent, and rootless Podman runs a container.
- **By hand, with a real model:** the isolation, editing the same file from both sides, the `auto` session mode, describing a pasted screenshot, stopping a background command by closing the buffer, and resuming the session. The agent was refused access to `sean`'s X11 display.
- **Antigravity:** `agy acp` starts and answers as the agent. No session was tried.

## Setup that worked

- User `agent`, UID 1500, only in its own group and `sourceshare` (GID 5568), which `sean` joins too. `loginctl enable-linger agent` keeps its systemd user manager running, which the wrapper needs.
- `/srv/s`: a btrfs subvolume owned by `sean:sourceshare`, mode `2775`, with `sourceshare:rwX` in both its ACL and its default ACL.
- `/etc/gitconfig`: `safe.directory = /srv/s/*`.
- `/etc/sudoers.d/agent`: `sean ALL=(agent) NOPASSWD: ALL`.

### The wrapper

`sudo -u agent` alone is not enough. When a session is closed, the agent exits because its input closes, but commands it started keep running, since `sean` may not signal another user's processes. This wrapper stops everything within about 3 seconds, even when the agent hangs:

```sh
#!/bin/bash
# Run a command as the agent user, for agent-shell-command-prefix, in a transient
# service of the agent's user manager. Stopping the wrapper stops the service,
# with everything the command started.
unit=agent-run-$$
as_agent=(sudo -n -H -u agent -- env XDG_RUNTIME_DIR=/run/user/1500)
if ! "${as_agent[@]}" test -x "$PWD"; then
    echo "agent-run: the agent user cannot enter $PWD; start from a project in /srv/s" >&2
    exit 1
fi
"${as_agent[@]}" systemd-run --user --quiet --collect --pipe --wait --unit="$unit" \
    --working-directory="$PWD" --property=TimeoutStopSec=3 \
    bash -lc 'exec "$@"' bash "$@" <&0 &
run_pid=$!
# shellcheck disable=SC2329
stop() {
    trap '' TERM
    "${as_agent[@]}" systemctl --user stop "$unit" 2>/dev/null
    exit 143
}
trap stop TERM INT HUP
wait "$run_pid"
```

A PID namespace made with `unshare` also stopped everything, but Podman does not work inside it.

The wrapper does not pass on environment variables that agent-shell sets, such as API keys. A login does not need them.

### Emacs

`agent-shell-text-file-capabilities` set to `nil` only tells the agent not to ask Emacs for files. In this version Emacs still carries out a request that arrives anyway, as `sean`: with the option off, the test agent read a file in `/home/sean` and wrote another. The two handlers have to be overridden:

```elisp
(setopt agent-shell-command-prefix '("/usr/local/bin/agent-run")
        agent-shell-text-file-capabilities nil)

(defun my--agent-shell-refuse-file-request (make-response)
  "Return a handler that refuses a file request, using MAKE-RESPONSE."
  (lambda (&rest args)
    (acp-send-response
     :client (map-elt (plist-get args :state) :client)
     :response (funcall make-response
                        :request-id (map-elt (plist-get args :acp-request) 'id)
                        :error (acp-make-error :code -32601
                                               :message "File access disabled")))))

(advice-add 'agent-shell--on-fs-read-text-file-request :override
            (my--agent-shell-refuse-file-request
             #'acp-make-fs-read-text-file-response))
(advice-add 'agent-shell--on-fs-write-text-file-request :override
            (my--agent-shell-refuse-file-request
             #'acp-make-fs-write-text-file-response))
```

The handlers are private functions of agent-shell, so an update could rename them and silently remove the protection. It needs an ERT test that sends such a request and expects an error.

## What it does not protect

- **Git hooks and configuration.** A hook that the agent wrote in a shared checkout ran as `sean` at the next `git commit`. The same applies to anything else in a checkout that `sean` runs, including playbooks. Separate clones would avoid the hooks, but not the need to review code before running it.
- **The network.** The agent can reach the LAN and the tailnet as `sean` can.
- **`/tmp`.** It can read whatever other users leave readable there.

## Known friction

- Projects have to be in `/srv/s` rather than `~/s`, since the agent cannot enter `/home/sean`. agent-shell starts in the current buffer's project, so starting it from the inbox in `~/u` fails too.
- A file created with mode `0600`, or moved into the checkout from elsewhere, does not get the group's access, and the other user cannot edit it.
- After the agent edits a file, it owns it. The group's access remains.
- The agent needs its own login for each harness, its own Git identity, its own copy of `~/.claude` (instructions and memory), and its own mise tools.

## Not tested

- An Antigravity session.
- Codex, `kslauncher` and libvirt VMs as the agent, and agents that use the running Emacs through `emacsclient`, which this isolation blocks.
- agent-kwin, and an agent's access to the NFS shares.

## Decisions

[`agent-user.md`](agent-user.md) is the plan that carries these out.

Agreed with the user, 2026-12-30:

- [x] Shared projects may live outside `~/s`.
- [x] The agent must not reach `/srv/tier1`, `/srv/tier2`, or anything else on the NFS server.
- [x] The agent may read and edit the org directory. It may move from `~/u` to a place both users can reach. Most of this repository's documentation is to move there eventually, and the agent should be able to work on it.
- [x] Share directories with an ACL for the agent user. This replaces the earlier wish to use only ordinary Linux permissions, which need setgid directories and a different umask.
- [x] The agent's harness configuration belongs to the role that creates the agent, as `copy` and `template` tasks. It does not come from `dotfiles/`.
- [x] The agent's home directory needs no btrbk snapshots.
- [x] The main Emacs configuration, agent-shell included, must keep working on a machine without the agent user or the wrapper, such as the work machine.
- [x] The agent gets no access to the running Emacs. If that becomes a problem, add a key binding that starts agent-shell without the wrapper, as `sean`, and not in `auto` mode.
- [x] The user and the agent work in the same source directory, this repository included. The agent does not get a clone of its own.
- [x] One user, `dev-bot3246`, runs every harness used for development: systems, servers, and code. The harnesses can read each other's logins. `ai-health-monitor` stays separate.
- [x] Other `*-bot3246` users may follow for other work, such as shopping research, so the role should not assume that there is only one.
- [x] The NFS shares are mounted below a directory that only `sean` can enter.
- [x] `s` and `u` go in `/srv/s` and `/srv/u`, without links from `~/s` and `~/u`. btrbk keeps only a few snapshots of them.
- [x] `sean` and the agent use the same VMs, whose contents need no protection from it.
- [x] The wrapper applies to Claude Code and Antigravity only, in the main Emacs configuration, so that Kiro on the work machine is not affected.
- [x] `claude` and `agy` in a terminal also run as the agent user, through aliases.
- [x] The workflow for this repository stays as it is: the user and the agent both edit `/opt/homelab-automation`, so the agent user gets write access to it. `h s` and a separate shared checkout belong to `vm-centric-workflow.md`, which is paused.
- [x] agent-kwin is a nice-to-have, at the end of the plan.
- [x] This plan and `vm-centric-workflow.md` stay separate. They have to fit together, but neither depends on the other being finished.

Open:

- [x] How agents run the test VMs. Access to the system's libvirt is close to root access. Decided in [`agent-user.md`](agent-user.md): the agent user is in the `libvirt` group, with a written rule, a libvirt hook, and polkit against reaching the host. That guards against a confused agent, not a malicious one.

## Considerations

Written while deciding. Where this section and the decisions above or `agent-user.md` differ, those are current.

### Linux permissions instead of ACLs

They are enough, tested 2026-12-30: setgid directories, a shared group, `git init --shared=group`, and umask `002` for both users. Each edited and committed the other's files, and files that Claude's Write and Edit tools made were writable by `sean`. With Fedora's default umask, `022`, it fails: the other user cannot write new files.

The cost is that `sean`'s umask changes for every file, not only shared ones. That is mostly harmless, since `sean`'s primary group is private, but SSH, for example, rejects some files that a group can write. A default ACL affects only the shared directories. Syncthing's service needs the same umask, for files it receives.

### Location

Decided: `/srv/s` and `/srv/u`. The user did not want `/home/shared`. The two candidates, neither tested:

- **`/srv/s` and `/srv/u`**, once the NFS shares have moved below their own locked directory. They belong to no single user, so a later bot can be given `u` without `s`, through a group for each.
- **`s` and `u` in `/home/dev-bot3246`**, with `sean` allowed in. This suits one bot. A second one that needs `u` would have to pass through the first one's home directory, and deleting the user with its home would delete both.

What the move involves:

- btrbk has to be told about `s` and `u`, as btrfs subvolumes of their own. The agent's home directory is another subvolume, which keeps it out of the snapshots of `home`.
- `~/u` can become a link to the new place, so `org-directory` stays the same on every machine. agent-shell would then have to start in the link's target, which `agent-shell-cwd-function` can return, because the agent cannot follow a path through `/home/sean`.
- The `syncthing` role's `syncthing_folders` has to name the real path. What the agent changes in the org directory reaches every host and the phone.

### Approving changes

Only for `vm-centric-workflow.md`, which is paused.

An earlier version of `vm-centric-workflow.md` treated staged changes as approved, but whoever can write to a repository's `.git` can change what is staged. A Git worktree does not help, because worktrees share one `.git`, with its branches, configuration, and hooks.

Approval happens instead when `h s` copies the shared checkout's changes to `/opt/homelab-automation`, which only root and `wheel` can write to. `vm-centric-workflow.md` describes it.

### NFS

Keeping the agent out of the shares takes more than the location of its own files. Read from the configuration, not tested:

- `/etc/fstab` gives the shares the `user` option, which lets any local user mount them, the agent included.
- The server's exports use `all_squash` with `anonuid` 1000, so it treats every client user as `sean`. The agent would probably be able to write as well as read.

Mounting the shares below a directory that only `sean` can enter would close this, both for the agent's own mounts and while `sean` has one mounted. Test it with a stand-in NFS server.

### The running Emacs

`emacsclient` can run any Lisp code as `sean`, so giving the agent the socket would undo the isolation. If losing it hurts, two replacements are possible: an Emacs of the agent's own with the same configuration, which answers most questions about functions, options, and key bindings; or a small service in `sean`'s Emacs that offers only fixed, read-only queries.

### agent-kwin

[agent-kwin](https://github.com/isac322/agent-kwin), formerly kwin-mcp, lets an agent start and operate graphical programs in a virtual KWin session. Its README says that this is not a sandbox: programs run with the user's own files and permissions. The agent user would supply that missing part, since its browser would have none of `sean`'s logins or cookies.

- It can also attach to a live desktop. The agent user could not reach `sean`'s.
- It needs Plasma 6 on Wayland, and an `XDG_RUNTIME_DIR`, which lingering provides. Without access to a GPU, it renders in software.
- The README does not say whether it works for a user without a graphical login, so that needs a test. It mentions a workaround for Fedora's SELinux policy.
- The project is young and MIT-licensed, and seems to have released 1.0 on 2026-12-26.

### Emacs on other machines

`init.el` already loads `machine-specific.el` from the Emacs directory if it exists, and it is not synced. The role that creates the agent can install the prefix and the refusal of file requests there, from one template, so nothing is copied between hosts by hand. The work machine then needs no condition, and on a homelab host a missing wrapper is an error, rather than a reason to run the agent as `sean` without saying so.
