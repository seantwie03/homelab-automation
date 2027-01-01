# VM-centric workflow plan

**Archived 2027-01-01, not finished.** Isolating the VMs' network (step 2), and `verify`, `refresh`, and several VMs at once (step 3), moved to step 8 of [`post-bootc-spike-plan.md`](../../post-bootc-spike-plan.md). The ground rules are in `AGENTS.md` on `main`. The separate shared directory, `h s`, `h undo`, and the changed nightly run (steps 4 to 6) are dropped: the user reviews changes in `/opt/homelab-automation` before `h test`. Nothing on the branch `vm-centric-workflow` is still needed.

**Paused, 2026-12-30.** The user finds that this plan adds a lot of complication for limited protection, and that [`agent-user.md`](agent-user.md) gives more for less, so that plan came first. It is finished since 2027-01-01: agents run as `dev-bot3246`, which has no `sudo`, no GitHub login, and no write access to `.git`. It kept today's workflow, with everyone editing in `/opt/homelab-automation`, and used nothing from this plan. Everything below is as it stood on 2026-12-30, before the agent user existed.

Status, 2026-12-30: the implementation is on the feature branch `vm-centric-workflow`, not on `main`. It has step 1 of "Building it" and the runner improvements in `vms/vm-test.py`, tested in a VM but not on a real host. Steps 2 to 7 are not started. The decisions below were agreed on 2026-12-29, but the user wants to do more research before going on, so some may change. To continue on another host or in a new agent session, start with "Building it".

Simplified 2026-12-30: there are two copies of the repository, the directory that the user and agents share, and `/opt/homelab-automation`. `h s` copies changes from the first to the second. The user wants to try this before settling on it. [`agent-user.md`](agent-user.md) is a separate plan, now finished, for running agents as their own user.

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

Writing changes and running them happen in different places. There are two copies of the repository on a host where changes are written, and only `/opt` on the others:

- **Shared directory:** a normal clone, where the user and agents both edit. It is at `~/s/homelab-automation`, or `/srv/s/homelab-automation`, in the directory for shared projects that [`agent-user.md`](agent-user.md) added. Nobody has to commit here.
- **`/opt/homelab-automation`:** what the host runs, what dotfile symlinks point to, and where the user reviews and commits. Only root and `wheel` can write to it, as today. Agents never edit it, and once they run as their own user, which is not in `wheel`, they cannot.
- **VM:** the only place an agent runs a playbook. `vms/vm-test.py` copies the shared directory into it.
- **GitHub:** the only route from one host to another.

### Running `h s` means approved

The user reviews the changes in the shared directory, which is the copy open in Emacs, and then runs `h s` and `h t`. `h s` copies without showing a difference or asking. Dotfiles in `/opt` are live, so they take effect at that moment.

`h t` and `h c` use what is in `/opt`, as today. What an agent edits after `h s` stays in the shared directory until the next one. What it edits between the review and `h s` is copied unseen, which the user accepts, so the agent should be idle by then. Agents never commit or push.

### Commands

Only the user runs these:

- `h s`, `sync` (new): first updates the shared directory to `main`, as described below. Then it copies the shared directory's files to `/opt`, new and deleted ones included. It leaves out files that Git ignores, and never copies anything from `.git`. It overwrites an edit made only in `/opt` and not committed, so commit that with `h c` first.
- `h t`: runs the host's playbook from `/opt`, as today. It also prints whether that exact version passed in the VM.
- `h c`: commits what is in `/opt` and pushes it, as today. It stops first if GitHub has newer commits. Then it updates the shared directory.
- `h undo` (new): puts `/opt` back to the last commit, with `git reset --hard` and `git clean`, which keeps files that Git ignores. The change is still in the shared directory. It restores files only, and does not reverse what a playbook did to the host.
- `h e`: opens the shared directory, if there is one, and otherwise `/opt`.
- `h g` and `h r`: as today. `h g` runs Git in `/opt`.

Agents run these:

- `vm-test.py apply`: tries the shared directory's current state in the VM, for quick iteration.
- `vm-test.py verify` (new): the last check before asking for review. It returns the VM to a snapshot that matches `main`, runs the playbook twice, requires 0 changes the second time, and records which version passed.

### Updating the shared directory

After `h c`, the shared directory still has the same changes uncommitted, on the old commit. `git pull --ff-only` refuses then, even with `--autostash`, because it would overwrite them. This works, tested 2026-12-30 with changed, new, and deleted files:

```sh
git add -A
git stash
git pull --ff-only
git stash pop
git reset
```

Git merges the stashed changes with the new commit, so what was committed disappears from the difference, and newer edits remain. If an edit conflicts with the new commit, it stops, and the stash still holds the edits. With nothing uncommitted, only the pull is needed.

It runs after `h c`, at the start of `h s`, and at the end of the nightly run. It pulls from GitHub over HTTPS, which needs no login. It runs as the directory's owner, not as the user, because Git can start programs named in a repository's hooks and configuration, and agents can write those. That protects the user once the owner is the agent's own user.

### Snapshots

The agent and the user never manage these by hand. The VM keeps `fresh-install`, for testing an install from nothing, and one snapshot with `main` applied, named after its commit.

### Keeping the VMs updated

Bootstrap stops `ansible-pull`, `dnf5-automatic`, and `ai-health-monitor` from running in the VMs. That stays: their timers would run while an agent's playbook does, and ansible-pull would replace the agent's changes with `main`. So a VM's packages only change when something updates them on purpose.

`vm-test.py refresh` does it between tests, never during one:

1. Returns the VM to its `main` snapshot, so nothing from a test is carried along.
2. Installs all package updates, and reboots.
3. Applies `main`, as on GitHub rather than in the shared directory, and requires 0 changes on a second run.
4. Replaces the snapshot. If any step fails, it keeps the old one and says why. That failure is useful too: an update has broken something before a real host installed it, or `main` itself has a problem.

`verify` runs `refresh` first when `main` has moved on or the snapshot is more than a month old. A new Fedora release gets a new VM instead, except when the upgrade itself is being rehearsed.

### Several VMs

Every host can have a VM. Day to day, one workstation, `desktop25-kde-vm`, and one server, `odroidh3plus-retroarch-vm`, are enough. The others are created when a change concerns them, such as desktop22's `wifi` role. `vm-test.py` accepts several VMs and runs their playbooks at the same time, each with its own log and list of changes. A host's memory and disk limit how many can run at once: each workstation VM has 8 GB of memory, and used about 13 GB of disk on desktop22.

### Network isolation

VMs run tasks that nobody has reviewed, so they can reach the internet but not the home network or the tailnet. Proposed: a firewalld policy in the `libvirt` role rejects traffic from the VMs' network to private addresses and to Tailscale's range, `100.64.0.0/10`. DHCP and DNS from the VM host keep working, since they do not leave the VMs' own network. An agent cannot lift the policy, because that needs root. It should take one small task file; if it turns out to be complicated, reconsider it.

The VM host itself still accepts SSH from VMs, by the default of firewalld's `libvirt` zone. Close that too, since nothing needs it.

Roles that use the home network, such as `network_storage`, are tested against a stand-in inside the VM or in another VM, as was done for NFS on 2026-12-29.

### The nightly run

At 3 AM, ansible-pull on every host does the following:

1. If `/opt` has uncommitted changes, stops there and sends a notification, as today. A test is probably in progress, and running `main` on that host unattended could make things worse. The user runs `h c` or `h undo`.
2. Updates `/opt` to `main` from GitHub, and runs the host's playbook, as today.
3. Updates the shared directory, if there is one. If that fails, the service still succeeds: it only means that work is in progress.

## Scenarios

### A change on this machine

1. The user and an agent agree on a step of a plan.
2. The agent edits roles or dotfiles in the shared directory. The host is unaffected, since it runs from `/opt`.
3. The agent tests it. For a role, it runs `vm-test.py apply` until the goal is met, then `vm-test.py verify`. For Emacs and Neovim, it uses the existing containers, which start in seconds. It then tells the user what changed and why, how it checked the goal, and what it could not test.
4. The user reviews the changes in the shared directory. If something is wrong, they tell the agent, and the work returns to step 2. Otherwise they run `h s`. Dotfiles are live from here on.
5. The user runs `h t`. It should make the same changes as in the VM. The user runs it again, and it should make 0 changes. A change to dotfiles alone may not need this.
6. The user tells the agent. The agent reads the log and inspects the host without changing it, and reports. For a check that needs root, it prints the commands, and the user runs them and pastes the output.
7. The user runs `h c`. GitHub, `/opt`, and the shared directory now hold the same commit.

If `h t` shows a problem, the agent fixes it in the shared directory, and the user runs `h s` again. If the idea is dropped, the user runs `h undo`. A package or service that the test added has to be removed separately.

The user can still edit a dotfile directly in `/opt` and commit it with `h c`, and programs that write through the symlinks, such as Neovim with `lazy-lock.json`, keep working.

### A change on another machine

1. The user follows the scenario above on one host, ending with `h c`.
2. At 3 AM, or when a host that was off or asleep is next on, each other host's ansible-pull updates `/opt` and runs the playbook. To avoid waiting, the user runs `h r` there.
3. If the host has a shared directory, it is updated too. Unfinished work there stays, unless it conflicts, in which case the user or an agent resolves it when they return to it.
4. If the run fails, or a test is in progress on that host, the user gets a notification.

## Decisions

Agreed, 2026-12-29, and still valid:

- [x] The two ground rules. Agents test only in VMs, and in the editor containers.
- [x] Approval comes before `h t`.
- [x] Changes reach other hosts automatically, through GitHub and `/opt`.
- [x] When a test is in progress, the nightly run does not touch `/opt` or run the playbook. It only notifies the user.
- [x] `h undo`.
- [x] Agents do not inspect anything that needs root on a real host. They print the commands, and the user runs them.
- [x] VMs are cut off from the home network, if that is not too complicated.
- [x] Every host can have a VM. One workstation and one server are enough day to day.
- [x] `vm-test.py refresh` updates the VMs, to start with when the snapshot is a month old.

Agreed, 2026-12-30:

- [x] The user and agents edit one shared directory.
- [x] `h s` copies it to `/opt`. There is no third copy.
- [x] `/opt` stays writable by `wheel`, instead of only by root. Anyone in `wheel` can do more damage in easier ways.
- [x] `h s` does not check who made the edits that it finds in `/opt`.
- [x] The user reviews in the shared directory, then runs `h s`, which does not ask. This replaces staging as the sign of approval.

No longer needed: staging as approval, saving stray edits in `/opt` as patches, and `nvim-update`, since Neovim can write its lock file again.

## Limits

Blocked commands protect against a confused agent, not a determined one. An agent running as `sean` can read `~/.ssh`, write to `/opt`, or use the GitHub login, whatever this workflow says. Preventing that means running agents as their own user, or in their own VM, without the user's keys. [`agent-user.md`](agent-user.md) did that, finished 2027-01-01: agents run as `dev-bot3246`, which can still change files in `/opt`, but not read `~/.ssh` or use the GitHub login.

## Building it

### The feature branch

The implementation is on the branch `vm-centric-workflow`. This plan is on `main`. The branch is merged into `main` only when the user decides that it is ready, because every host applies `main` at 3 AM.

- **Work in a clone at `~/s/homelab-automation`, not in `/opt/homelab-automation`.** This is the shared directory of the design, so it starts step 4 early. `/opt` stays on `main`, and that host keeps getting its nightly updates.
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
4. The Ansible collections, which the `ansible_pull` role installs for every user, and which `vm-test.py bootstrap` copies to the VM.
5. A VM, created as `vms/README.md` describes. Run `kslauncher` in the clone's `vms/` directory instead of using `h k`, which uses `/opt`.

An agent that picks this up reads this whole file, `AGENTS.md` and `vms/README.md` on the branch, and step 11 of [`post-bootc-spike-plan.md`](../../post-bootc-spike-plan.md). It then asks the user which decisions have changed before it builds anything: on 2026-12-30 the user had new thoughts and wanted more research first.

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
- The Mason tools that need `npm` or Java, which the Neovim container lacks.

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
- **`verify`:** needs a name for "exactly this version". Git's tree hash fits, because it depends only on the files' content and names: `git write-tree` with a temporary index gives it for the shared directory and for `/opt`. The two match only when everything that was verified has been copied, which is what `h t` has to report.
- **`refresh`:** needs `main` as on GitHub, so it must send files from a fetched commit rather than from the shared directory.
- **Several VMs:** each has its own log already, but their live output would mix. Print it to the logs only, and show the lists at the end.
- **Question:** where does `verify` record a pass? `~/.local/state/homelab-vms/` is the obvious place, but an agent can write there, so `h t` can only treat the record as information.
- **Done when:** the logic has tests in `vms/tests/`, `refresh` keeps the old snapshot when a step fails, and two VMs pass `verify` at the same time.

#### 4. [ ] The shared directory

- Create it on each host where changes are written, and move agent sessions to it.
- Claude Code keeps its memory per directory. Copy `~/.claude/projects/-opt-homelab-automation/memory/` to the new directory's folder.
- Add its path to the `git -C` rule in `.codex/rules/default.rules`.
- Look for tools and skills that assume `/opt`: `h k`, the editor containers, and `query-running-emacs`.
- **Done when:** an agent started there has the ground rules and its memory, and `vm-test.py apply` and both editor containers work from there.

#### 5. [ ] Change `h`

- **Now:** `roles/system/ansible_pull/templates/h.sh.j2`. `h t` runs `ansible-pull --force`, which runs whatever is in `/opt`. `h c` runs `git add .`, commits, and pushes.
- **Change:** a new `s` and `undo`, the update of the shared directory after `h c`, and the completion in `h_completion.bash.j2`. `h t` and `h c` otherwise stay close to what they are.
- `h s` lists the shared directory's files with Git, run as that directory's owner. `sync_files` in `vm-test.py` has the same rules for new, deleted, and ignored files. Ignored files in `/opt`, such as the `machine-specific.conf` links that roles create, must survive.
- `h s` creates files that `wheel` can write, and must not follow a symlink from the shared directory.
- **Question:** what should `h s` do on a host without a shared directory?
- **Question:** should these work on a feature branch? This branch shows the need, and today they do not.
- Test that a hook and a `core.fsmonitor` program planted in the shared directory's `.git` never run as the user during `h s`, `h t`, or `h c`.
- **Done when:** these work in a VM, with a local bare repository in place of GitHub: added, changed, deleted, and renamed files, an edit after `h s`, a conflict, a failed playbook, `h undo` after a test, and new commits on the remote.

#### 6. [ ] The nightly run

- **Now:** `ansible-pull.service` runs `ansible-pull`, and fails when `/opt` has uncommitted changes. `ansible-pull-notify.sh.j2` recognizes that by its message in the log.
- **Change:** update the shared directory afterward, without failing the service. The notification about uncommitted changes names `h c` and `h undo`.
- **Done when:** each of these gives the right result and notification in a VM: a clean `/opt`, a test in progress, no network, a failed playbook, and a shared directory with unfinished work, with and without a conflict. The VM needs its `99-skip-in-vm.conf` for ansible-pull removed for this.

#### 7. [ ] Documentation

Update `AGENTS.md`, whose section on dotfiles says that they are edited live and committed from `/opt`, the top-level `README.md`, the README and `MONITORING.md` of `ansible_pull`, `vms/README.md`, and step 8 of `post-bootc-spike-plan.md`. Do each step's share together with that step, and use this one to look for what was missed.
