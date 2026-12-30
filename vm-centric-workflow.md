# VM-centric workflow plan

Status, 2026-12-30: the implementation is on the feature branch `vm-centric-workflow`, not on `main`. It has step 1 of "Building it" and the runner improvements in `vms/vm-test.py`, tested in a VM but not on a real host. Steps 2 to 7 are not started. The decisions below were agreed on 2026-12-29, but the user wants to do more research before going on, so some may change. To continue on another host or in a new agent session, start with "Building it".

## Requirements

Sean's own words, from 2026-12-29:

> One ground rule. I NEVER want an AI Agent to run `h t`, `h r` or equivalent. The reason being, I don't want a prompt-injected (or just confused) agent to write an ansible task that does something malicious like copy my ssh keys to a remote server and run the playbook containing that task on my real host.
>
> Another ground rule. I NEVER want an AI Agent to git commit nor git push. I never want a prompt-injected (or just confused) agent to write a malicious ansible task and commit it causing another host to run it.
>
> If an agent wants to test a task and iterate towards a goal they should do that only in the VM. This is the main purpose of the VM. A safe place to AI Agents to iterate during homelab automation development.
>
> This morning I had a good rhythm with an agent. The workflow went like this:
>
> 1. User and agent develop a plan (like post-bootc-spike-plan.md)
> 2. Agent works on some medium-complexity step in that plan testing changes as needed in the VM
> 3. Once agent has verified the step's goal is accomplished and the playbook is idempotent, notify the user to review the changes.
> 4. Once user approves, user will run `h t` twice to verify the first run applies the appropriate changes and the second run applies 0 changes.
> 5. The user will notify the agent the `h t` runs have completed. The agent wil inspect the system to verify the desired state has been reached and notify the user.
> 6. The user will commit and push the change.

Two more came out of the discussion:

- Review and approval happen before `h t`, which does not ask for either.
- A change pushed from one host reaches every other host automatically, with no manual step.

## Problems with today's setup

- **Agents' dotfile edits skip review.** `/opt/homelab-automation` is both where changes are written and what the host runs. Shell, Emacs, Neovim, and other dotfiles are symlinks into it, so an agent's edit is live at once, without `h t`.
- **What runs may not be what was reviewed.** `h t` runs, and `h c` commits, whatever is in `/opt` at that moment, including anything changed after the review.
- **Unfinished work blocks updates.** ansible-pull skips its run when `/opt` has uncommitted changes.
- **Only good behavior enforces the ground rules.** `sudo` asks for a password, which protects `h t` and `h r`, but the GitHub CLI is logged in with write access, and neither agent's settings block commits, pushes, or playbook runs. `AGENTS.md` lists `h test` as a common command, and the `ansible-commands` skill allows a playbook run with permission. Step 1 of "Building it" closes the gaps in the settings, `AGENTS.md`, and the skill, once the feature branch is merged.
- **VMs can reach the home network.** On 2026-12-29, one connected to odroidh3plus.

## The design

Writing changes and running them happen in different places:

- **Working directory:** a normal clone at `~/s/homelab-automation`. The user and agents edit here, and the user reviews and commits here. A host needs one only if changes are written on it.
- **VM:** the only place an agent runs a playbook. `vms/vm-test.py` copies the working directory into it.
- **`/opt/homelab-automation`:** a disposable copy that the host runs, and that dotfile symlinks point to. It holds either `main` or the change being tested. Only root can write to it, so neither an agent nor the user can change it by accident.
- **GitHub:** the only route from one host to another.

### Staged means approved

The user approves a change by staging it in the working directory. `h t` and `h c` use only what is staged. If an agent edits a file after the review, that edit is unstaged, so it is neither run nor committed, and `h t` says that it left something out. Agents never stage, commit, or push.

### Commands

Only the user runs these:

- `h e`: opens the working directory instead of `/opt`. Otherwise it is unchanged, and nothing in this workflow depends on it.
- `h g`: runs Git in the working directory, so `h g pull` still fetches a recent change by hand.
- `h t`: puts the staged version in `/opt` and runs the host's playbook. It asks nothing, but prints whether that exact version passed in the VM. It runs `ansible-playbook` rather than `ansible-pull`, which could replace the test with `main` before running. Root never runs Git in the working directory, because a repository's own Git configuration can start programs; `h` exports the staged files as the user, and root only copies them.
- `h c`: commits the staged version, pushes it, and updates `/opt`. It warns if that version is not the one last run with `h t`, and stops if GitHub has newer commits, so that an untested combination is not pushed.
- `h undo`: puts `/opt` back to the last commit, with `git reset --hard` and `git clean`, which keeps files that Git ignores. It restores files only, and does not reverse what a playbook did to the host.
- `h r`: starts ansible-pull now instead of at 3 AM, as today.

Agents run these:

- `vm-test.py apply`: tries the working directory's current state in the VM, for quick iteration.
- `vm-test.py verify` (new): the last check before asking for review. It returns the VM to a snapshot that matches `main`, runs the playbook twice, requires 0 changes the second time, and records which version passed.

### Snapshots

The agent and the user never manage these by hand. The VM keeps `fresh-install`, for testing an install from nothing, and one snapshot with `main` applied, named after its commit.

### Keeping the VMs updated

Bootstrap stops `ansible-pull`, `dnf5-automatic`, and `ai-health-monitor` from running in the VMs. That stays: their timers would run while an agent's playbook does, and ansible-pull would replace the agent's changes with `main`. So a VM's packages only change when something updates them on purpose.

`vm-test.py refresh` does it between tests, never during one:

1. Returns the VM to its `main` snapshot, so nothing from a test is carried along.
2. Installs all package updates, and reboots.
3. Applies `main`, as on GitHub rather than in the working directory, and requires 0 changes on a second run.
4. Replaces the snapshot. If any step fails, it keeps the old one and says why. That failure is useful too: an update has broken something before a real host installed it, or `main` itself has a problem.

`verify` runs `refresh` first when `main` has moved on or the snapshot is more than a month old. A new Fedora release gets a new VM instead, except when the upgrade itself is being rehearsed.

### Several VMs

Every host can have a VM. Day to day, one workstation, `desktop25-kde-vm`, and one server, `odroidh3plus-vm`, are enough. The others are created when a change concerns them, such as desktop22's `wifi` role. `vm-test.py` accepts several VMs and runs their playbooks at the same time, each with its own log and list of changes. A host's memory and disk limit how many can run at once: each workstation VM has 8 GB of memory, and used about 13 GB of disk on desktop22.

### Network isolation

VMs run tasks that nobody has reviewed, so they can reach the internet but not the home network or the tailnet. Proposed: a firewalld policy in the `libvirt` role rejects traffic from the VMs' network to private addresses and to Tailscale's range, `100.64.0.0/10`. DHCP and DNS from the VM host keep working, since they do not leave the VMs' own network. An agent cannot lift the policy, because that needs root. It should take one small task file; if it turns out to be complicated, reconsider it.

The VM host itself still accepts SSH from VMs, by the default of firewalld's `libvirt` zone. Close that too, since nothing needs it.

Roles that use the home network, such as `network_storage`, are tested against a stand-in inside the VM or in another VM, as was done for NFS on 2026-12-29.

### The nightly run

At 3 AM, ansible-pull on every host does the following. Steps 2 to 5 happen only when no test is in progress:

1. **If a test is in progress, stops there and sends a notification.** It leaves `/opt` exactly as it is, and runs nothing. A test is in progress from the first `h t` until `h c` or `h undo`. The host may be in a state that `main` has never been applied to, so running `main` on it unattended could make things worse. The notification says to run one of those two. This is not a failure of the service.
2. Saves any other edits in `/opt`, such as one made with `sudo`, as a patch file outside the repository, and mentions it in the notification.
3. Resets `/opt` to `main` from GitHub.
4. Runs the host's playbook.
5. As the user, fast-forwards the working directory, if there is one. Git does this even when there is unfinished work, as long as the new commits do not touch the same files. If it cannot, the working directory stays as it is, and the service still succeeds: it only means that work is in progress.

`h t` and `h undo` also save edits that they did not make themselves before they replace anything in `/opt`.

## Scenarios

### A playbook change on this machine

1. The user and an agent agree on a step of a plan. The nightly run has already brought the working directory up to date, or the user runs `h g pull`.
2. The agent edits roles in the working directory. The host is unaffected, since it runs from `/opt`.
3. The agent runs `vm-test.py apply` on the VMs that the change concerns, reads the list of changed and failed tasks, inspects the VM, and repeats until the goal is met.
4. The agent runs `vm-test.py verify`. It then tells the user what changed and why, which tasks changed in the VM, how it checked the goal, and what the VM could not test.
5. The user reviews the diff in the working directory, and stages what they approve. If something is wrong, they tell the agent, and the work returns to step 2.
6. The user runs `h t`. It should make the same changes as in the VM. The user runs it again, and it should make 0 changes.
7. The user tells the agent. The agent reads the log and inspects the host without changing it, compares the result with the VM's, and reports. It cannot use root: for a check that needs it, it prints the commands, and the user runs them and pastes the output.
8. The user runs `h c`. GitHub, the working directory, and `/opt` now hold the same commit.

If `h t` shows a problem, the agent fixes it in the working directory and verifies it in the VM again. The earlier version stays staged, so the user's next review shows only what is new since then. If the idea is dropped, the user runs `h undo`. A package or service that the test added has to be removed separately.

If the user stops after `h t` without either, the nightly run leaves the host alone and reminds them. The host gets no updates from GitHub until they run `h c` or `h undo`. After `h undo`, the next run applies `main`; the user decides first whether anything the test did needs reversing by hand.

### A dotfile change on this machine

By an agent:

1. The agent edits the dotfile in the working directory. The user's live configuration does not change.
2. The agent tests it. For Emacs and Neovim, the most-edited configurations, it uses the existing containers: they start in seconds, need no `h t`, mount the configuration read-only, and take it from the working directory. The VM is for what a container lacks: a graphical session, the role that installs the editor, and every other dotfile.
3. The user reviews and stages it, then runs `h t`, which puts it in `/opt`. The symlinks make it live, though a running program may have to reload it.
4. The user runs `h c`.

By the user, this is the same without the agent. A quick experiment on the live file needs `sudo`, and lasts until the next `h t`, `h undo`, or nightly run, which saves it as a patch.

Neovim is the exception that needs a new habit. `:Lazy update` writes `lazy-lock.json` next to the configuration, which is in `/opt`, so it can no longer save it. Instead, `nvim-update` updates everything with the working directory's configuration, then opens Neovim's health check. The user stages and commits the lock file like any other change:

```sh
nvim-update() {
    local config_home=~/s/homelab-automation/dotfiles

    # Mason runs in a second process, so that it uses the updated plugins.
    XDG_CONFIG_HOME="$config_home" nvim --headless '+Lazy! sync' +qa || return
    XDG_CONFIG_HOME="$config_home" nvim --headless +MasonUpdate +MasonToolsUpdateSync +qa || return
    XDG_CONFIG_HOME="$config_home" nvim +checkhealth
    echo "Review and commit $config_home/nvim/lazy-lock.json"
}
```

It is a function in `.bash_functions`, because an alias that long is hard to read. `:Lazy sync` also removes plugins that the configuration no longer lists. The commands were tested in the Neovim container on 2026-12-29, except the health check, which needs a terminal.

### A playbook or dotfile change on another machine

For example, a change made on desktop25:

1. The user follows one of the scenarios above on desktop25, ending with `h c`, which pushes the commit.
2. At 3 AM, or when a host that was off or asleep is next on, each other host's ansible-pull resets `/opt` to the new commit. Changed dotfiles are live from that moment.
3. ansible-pull runs the host's playbook, which applies changed roles.
4. If the host has a working directory that can be fast-forwarded, it is updated too.
5. If the run fails, the user gets a notification, as today.

No one has to do anything on the other hosts. The one thing that holds a host back is a test in progress on it. To avoid waiting for 3 AM, the user runs `h r` there.

If another host has unfinished work in its working directory, it still gets the change through `/opt`. The working directory is fast-forwarded too, unless the change touches the same files. In that case the user merges it when they return to that work. If they run `h c` first, it stops, and they pull and test again.

## Decisions

Agreed, 2026-12-29:

- [x] The two ground rules. Agents test only in VMs, and in the editor containers.
- [x] Approval comes before `h t`.
- [x] Changes reach other hosts automatically, through GitHub and `/opt`.
- [x] The working directory is the real repository, at `~/s/homelab-automation`, and `/opt` only receives.
- [x] Staged means approved.
- [x] `/opt` is writable only by root. If that is too annoying in practice, loosen it.
- [x] When no test is in progress, the nightly run wipes uncommitted changes in `/opt`, after saving them as a patch.
- [x] When a test is in progress, the nightly run does not touch `/opt` or run the playbook. It only notifies the user, who can wipe `/opt` with `h undo`.
- [x] The nightly run fast-forwards the working directory when it can, and does not fail when it cannot.
- [x] `h undo`.
- [x] `h e` opens the working directory, and has no other part in the workflow.
- [x] Agents do not inspect anything that needs root on a real host. They print the commands, and the user runs them.
- [x] VMs are cut off from the home network, if that is not too complicated.
- [x] Every host can have a VM. One workstation and one server are enough day to day.
- [x] Only two programs are known to write through the symlinks: Neovim, to `lazy-lock.json`, and Antigravity, to `~/.config/antigravity`. On the feature branch, the `antigravity` role no longer links that directory.
- [x] Neovim's plugins are updated from the working directory, with `nvim-update`, which also updates Mason's tools and opens the health check.
- [x] `vm-test.py refresh` updates the VMs, to start with when the snapshot is a month old.

## Limits

Staging and blocked commands protect against a confused agent, not a determined one. An agent running as `sean` can read `~/.ssh`, change what is staged, or use the GitHub login, whatever this workflow says. Preventing that means running agents as their own user, or in their own VM, without the user's keys. That is step 11 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md), and the ground rules are a reason to do it sooner.

## Building it

### The feature branch

The implementation is on the branch `vm-centric-workflow`. This plan is on `main`. The branch is merged into `main` only when the user decides that it is ready, because every host applies `main` at 3 AM.

- **Work in a clone at `~/s/homelab-automation`, not in `/opt/homelab-automation`.** This is the working directory of the design, so it starts step 4 early. `/opt` stays on `main`, and that host keeps getting its nightly updates.
- **Start agents in the clone, with the branch checked out.** Until the merge, `main` has neither the ground rules in `AGENTS.md` nor the blocked commands, and its `AGENTS.md` still lists `h test` as a common command. The ground rules under "Requirements" apply on `main` too.
- **Plan changes go to `main`,** then `main` is merged into the branch. If both branches change this file, the merge can conflict.
- **Only the user commits, merges, switches branches, and pushes.** For the clone, use plain `git`: today's `h g` and `h c` work in `/opt`. On a feature branch, `h c` would also commit to that branch but push only `main`.
- **Do not test the branch with `h t`.** It does not name a branch, so when `/opt` is clean, ansible-pull checks out and applies `main`, even if `/opt` was on the feature branch. "Merging the branch" below has the command to use.

### Setting up another host

The branch and this plan are all that moves between hosts. Agent sessions, Claude Code's memory, VMs, and VM logs stay on the host that made them. desktop22 has the only VM so far, `x1carbon18-kde-vm`.

The user runs:

```sh
git clone https://github.com/seantwie03/homelab-automation.git ~/s/homelab-automation
cd ~/s/homelab-automation
git switch vm-centric-workflow
```

The `cli` role makes Git push to GitHub over SSH, so the HTTPS address works for pushing too.

That is enough for research and for changing the plan. Testing in a VM also needs:

1. The `libvirt` role, which every host's playbook has.
2. `kslauncher`, which no role installs: `git clone git@github.com:seantwie03/kslauncher.git ~/s/kslauncher`, then `uv tool install --editable ~/s/kslauncher`. `~/.local/bin` must be on `PATH`; an agent's shell may lack it. `kslauncher doctor` checks the rest.
3. The Fedora installation ISOs that `vms/README.md` lists, in `/var/lib/libvirt/images/isos/`.
4. The Ansible collections in the user's home directory, from which `vm-test.py bootstrap` copies them: `ansible-galaxy collection install -r collections/requirements.yml`.
5. A VM, created as `vms/README.md` describes. Run `kslauncher` in the clone's `vms/` directory instead of using `h k`, which uses `/opt`.

An agent that picks this up reads this whole file, `AGENTS.md` and `vms/README.md` on the branch, and step 11 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md). It then asks the user which decisions have changed before it builds anything: on 2026-12-30 the user had new thoughts and wanted more research first.

### What the branch contains

Step 1, the ground rules:

- `AGENTS.md`: the section "Ground Rules for Agents", and a separate list of the commands that only the user runs.
- `.claude/settings.json`: `deny` rules for playbook runs, root, staging, committing, and pushing. `gh api` asks first.
- `.codex/rules/default.rules`: the same rules, except that `sudo` is forbidden only with Ansible commands and `h`. Rules in a project apply to every user who trusts it, and `ai-health-monitor` runs Codex here and needs some `sudo` commands.
- `dotfiles/codex/rules/user.rules`: forbids `sudo`, `pkexec`, and `run0` for `sean` alone. The `codex` role links it to `~/.codex/rules/`, so it has no effect on a host until the role has run there.
- `.agents/hooks.json` and `.agents/hooks/`: Antigravity has no permission rules per project, so a hook applies the `deny` and `ask` rules of `.claude/settings.json` to its shell commands. It has unit tests.
- `.agents/skills/ansible-commands/`: agents never run a playbook on a real host, not even in check mode. `ansible-lint` finds syntax errors and unknown modules.
- The `antigravity` role: `~/.config/antigravity` becomes a normal directory instead of a link into this repository, where `agy` wrote a file with an ID when the user signed in. `dotfiles/antigravity` is deleted. The ID is still in the Git history.

Improvements to `vms/vm-test.py`, on which step 3 builds:

- It sends the files that a pull would bring, plus new files that Git does not ignore, and leaves the VM's own ignored files alone.
- An Ansible callback plugin, `vms/callback_plugins/vm_report.py`, records each changed and failed task. Each run ends with that list, and its full output is saved under `~/.local/state/homelab-vms/<vm>/`.
- `vms/tests/` tests the runner's own logic without a VM.

### What was checked, and what was not

Checked on desktop22, 2026-12-29:

- In `x1carbon18-kde-vm`, x1carbon18's playbook made 11 changes and then 0. The `codex` role, which that playbook lacks, was run alone: 7 changes and then 0.
- Claude Code refused samples of the blocked commands in a live session, and so did Antigravity with `git commit`. Codex's rules gave the right answers in `codex execpolicy check`.
- The unit tests of the hook, `ansible-lint`, and `ec` pass.

Not checked:

- The branch on any real host.
- Codex's rules in a live session.
- The `antigravity` role when `~/.config/antigravity` is a link whose target is gone. That is the state of every host that has pulled the merge, because the pull deletes the target before the role runs. The VM's link still had its target. **Test this in a VM before merging.**
- `:checkhealth` in `nvim-update`, and the Mason tools that need `npm` or Java, which the Neovim container lacks.

Known weaknesses:

- The rules match how a command is written, so another spelling can get past them. See "Limits".
- Antigravity runs the command anyway if the hook cannot start or takes too long.
- The `git -C` rule in `.codex/rules/default.rules` names only `/opt/homelab-automation`, so it does not cover the clone.

### Merging the branch

The branch does not have to wait for every step. Step 1 is useful on its own, and merging it early gives every host the ground rules.

Test on a real host only when ready to merge the same day. After the branch's `antigravity` role has run, `main`'s version fails, because Ansible refuses to replace a directory with a link. If the branch is not merged by 3 AM, that host's nightly run fails there.

1. The agent verifies the branch in a VM, with `main` merged into it.
2. The user reviews it with `git diff main...vm-centric-workflow`, and pushes it.
3. On one host, with no uncommitted changes in `/opt`, the user runs this twice. The second run should make 0 changes:

   ```sh
   sudo ansible-pull --limit localhost --accept-host-key \
       --directory /opt/homelab-automation \
       --url https://github.com/seantwie03/homelab-automation.git \
       --checkout vm-centric-workflow \
       --diff "$(hostname --short).yml"
   ```

4. The agent inspects the host without changing it. `agy` may ask the user to sign in again.
5. In the clone, the user merges and pushes. The nightly run puts `/opt` back on `main`:

   ```sh
   git switch main
   git pull --ff-only
   git merge vm-centric-workflow
   git push origin main
   ```

### Steps

A possible order. A ticked step is finished on the branch, not necessarily merged. The approaches and questions below are starting points, written 2026-12-30; except where a result is given, nothing in steps 2 to 7 has been tried.

#### 1. [x] Ground rules

Put the ground rules in `AGENTS.md`, correct the `ansible-commands` skill, and block commits, pushes, staging, and playbook runs in the settings of Claude Code, Codex, and Antigravity.

#### 2. [ ] Isolate the VMs' network

- **Now:** the `homelab-vms` network uses NAT on `192.168.124.0/24`. Its bridge, `virbr1` on desktop22, is in firewalld's `libvirt` zone, together with `virbr0` of the `default` network.
- **Change:** a task file in the `libvirt` role adds the firewalld policy described under "Network isolation", and closes SSH from the VMs to their host. `ansible.posix.firewalld` is already used by other roles; check that it can express the whole policy.
- **Question:** should this cover every VM? A rule for the whole `libvirt` zone also affects the `default` network, which other VMs may use. Otherwise, `homelab-vms` needs its own zone, which libvirt can set on a network's bridge. Check whether `kslauncher` can do that.
- **Question:** do Docker's or Tailscale's own firewall rules, or IPv6, offer a way around the policy?
- **Done when:** from a VM, the internet, DNS, and `dnf` work, while odroidh3plus, the router, a tailnet address, and SSH to the VM host do not. SSH from the host to the VM, and `vm-test.py apply`, still work. The host's playbook makes 0 changes on its second run, and the policy is still there after a reboot.
- **Limit of testing:** the policy belongs on the VM host, so a VM can show that the role applies cleanly, but not that it isolates anything, unless it runs a VM of its own. The user has to apply it to a real host for the rest.

#### 3. [ ] `verify`, `refresh`, automatic snapshots, and several VMs

- **Now:** `vm-test.py` has `bootstrap`, `sync`, and `apply`. `apply` takes one VM, and `--revert SNAPSHOT` returns it to a snapshot first. Snapshots are made by hand.
- **`verify`:** needs a name for "exactly this version". Git's tree hash fits, because it depends only on the files' content and names: `git write-tree` gives the staged version's, and a temporary index gives the working directory's without touching what is staged. The two match only when everything that was verified has been staged, which is what `h t` has to report.
- **`refresh`:** needs `main` as on GitHub, so it must send files from a fetched commit rather than from the working directory.
- **Several VMs:** each has its own log already, but their live output would mix. Print it to the logs only, and show the lists at the end.
- **Question:** where does `verify` record a pass? `~/.local/state/homelab-vms/` is the obvious place, but an agent can write there, so `h t` can only treat the record as information.
- **Done when:** the logic has tests in `vms/tests/`, `refresh` keeps the old snapshot when a step fails, and two VMs pass `verify` at the same time.

#### 4. [ ] The working directory

- Create the clone on each host where changes are written, and move agent sessions to it.
- Claude Code keeps its memory per directory. On desktop22, copy `~/.claude/projects/-opt-homelab-automation/memory/` to the new directory's folder.
- Add the clone's path to the `git -C` rule in `.codex/rules/default.rules`.
- Add `nvim-update` to `.bash_functions`.
- Look for tools and skills that assume `/opt`: `h k`, the editor containers, and `query-running-emacs`.
- Before `/opt` on desktop22 stops being a normal repository, check it for stashes and unpushed branches. `~/s/homelab-automation-immutable` is a worktree of it, on the branch `immutable`, so it depends on `/opt/homelab-automation/.git`.
- **Done when:** an agent started in the clone has the ground rules and its memory, and `vm-test.py apply` and both editor containers work from there.

#### 5. [ ] Change `h`

- **Now:** `roles/system/ansible_pull/templates/h.sh.j2`. `h t` runs `ansible-pull --force`, which runs whatever is in `/opt` when there are uncommitted changes. `h c` runs `git add .`, commits, and pushes.
- **Change:** `e`, `g`, `t`, and `c`, a new `undo`, and the completion in `h_completion.bash.j2`. See "Commands".
- `h t` exports the staged files as the user, for example with `git checkout-index`, and root copies them. The copy must delete what was deleted, but keep files that Git ignores, such as the `machine-specific.conf` links that roles create. `sync_files` in `vm-test.py` solves the same problem.
- `h t` marks a test as in progress, and `h c` and `h undo` clear the mark. The nightly run depends on it, so it belongs in a place that only root can write.
- **Question:** what should `h t` and `h c` do on a host without a working directory?
- **Question:** should they work on a feature branch? This branch shows the need, and today they do not.
- **Done when:** these work in a VM, with a local bare repository in place of GitHub: added, changed, deleted, and renamed files, an edit after staging, a failed playbook, `h undo` after a test, and new commits on the remote.

#### 6. [ ] The nightly run, and `/opt` writable only by root

- **Now:** `ansible-pull.service` runs `ansible-pull` directly and fails when `/opt` has uncommitted changes, as it did on desktop22 on 2026-12-30. `ansible-pull-notify.sh.j2` recognizes that by its message in the log. The task "wheel group can edit" gives `wheel` write access on every run.
- **Change:** a script in `/usr/local/bin` does the steps listed under "The nightly run". The service keeps its Snapper snapshots, its sleep lock, and its log.
- Do this after step 5. Without the new `h t`, nobody could put a change in `/opt`.
- Test that dotfiles still work when `/opt` is read-only for the user. Only Neovim and Antigravity are known to write through the links, but nobody has looked at every program.
- **Question:** where do the saved patches go, and when are they deleted? They can hold anything that was in `/opt`, so only the user and root should be able to read them.
- **Question:** does `ai-health-monitor`, which works in `/opt`, need to write there?
- **Done when:** each of these gives the right result and notification in a VM: a clean `/opt`, a test in progress, a stray edit, no network, a failed playbook, and a working directory that cannot be fast-forwarded. The VM needs its `99-skip-in-vm.conf` for ansible-pull removed for this.

#### 7. [ ] Documentation

Update `AGENTS.md`, whose section on dotfiles says that they are edited live and committed from `/opt`, the top-level `README.md`, the README and `MONITORING.md` of `ansible_pull`, `vms/README.md`, and step 8 of `post-bootc-spike-plan.md`. Do each step's share together with that step, and use this one to look for what was missed.
