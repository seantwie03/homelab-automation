# Capability test plan

Archived 2027-01-01. What was still open is in steps 8d and 8e of [`post-bootc-spike-plan.md`](../../post-bootc-spike-plan.md), except the ideas for more tests, which are below.

Written 2027-01-01, and simplified the same day. It replaces the capability test items of steps 8a, 8d, and 8e in [`post-bootc-spike-plan.md`](../../post-bootc-spike-plan.md).

## Goal

A capability test answers "can I do X?": run a rootless container, resolve a name through NextDNS, mount a share without `sudo`. Run the tests after a change, an upgrade, or a reinstall.

- The same tests run in the VMs and on the real hosts.
- Adding a test means adding a function to a file in the role.
- A host runs only the tests of the roles in its playbook, including dependencies.
- Each test decides whether it may change a real host. There is no general rule.
- A whole run takes less than 10 seconds, so that there is no reason to skip it.

"Is something slowly going wrong?" is a different question, and stays with `MONITORING.md` and the health monitor, which also reads the tests' results.

## Design

Decided 2027-01-01.

```text
roles/conftest.py                            picks the host's roles
roles/capabilities.py                        the helpers that tests import
roles/runtimes/podman/README.md
roles/runtimes/podman/MONITORING.md
roles/runtimes/podman/test_capabilities.py   the role's tests
```

```python
def test_a_public_name_resolves_encrypted() -> None:
    output = run("resolvectl query --cache=no fedoraproject.org")
    assert "encrypted transport: yes" in output, output


def test_a_short_name_resolves_in_the_search_domain(role_vars: RoleVars) -> None:
    output = run("resolvectl query --cache=no capability-test")
    assert f"capability-test.{role_vars['nextdns_search_domain']}" in output, output
```

- **Choosing tests:** `conftest.py` reads the roles of `$(hostname --short).yml` and their dependencies in `meta/main.yml`, and skips the files of all other roles. If it cannot find one, it fails, rather than running nothing. It does not use `ansible-playbook --list-tasks`, which leaves out `nodejs`, since that role's only task includes another role.
- **Account:** tests run as the user who starts them, `sean`, not as root. A test about the agent user uses `agent-run`.
- **Root:** a few tests may use `sudo`, decided 2027-01-01, and `h t` then asks for the password once, at the start. They are skipped with a reason where nobody can type it, as in a nightly run. These commands run in the terminal's own session, since `sudo` remembers the password only there.
- **Helpers:** one runs a command with a time limit and shows its output when it fails. The other expects a command to be refused, for a given reason, as `expect_refused` in `check-agent-user.sh` does.
- **Variables:** the `role_vars` fixture combines the role's defaults, the play's variables, and those beside the role in the playbook. It does not resolve Jinja, and fails for a value that contains `{{`. When a variable gets such a value, its tests may need an update too. `test_capabilities.py` is in the same directory as the role, which makes that easier to remember.
- **pytest:** the one that the unit tests use, from `uv.lock`, run with `uv run pytest roles --no-cov`. `mise run check` still runs only the unit tests. odroidh3plus gets the `python` role, for `uv`.
- **uv's environment:** `h t` keeps it in `sean`'s home directory, with `UV_PROJECT_ENVIRONMENT`, and not in the repository's `.venv`. The agent user can write there, and Git ignores it, so a review would not show a change.
- **Large roles:** one file for each role to start with. Decide how to split it when one gets too long, perhaps `cli`.
- **Environment:** commands that a test runs do not see the Python and Ansible that `uv run` adds for pytest itself.

### Commands

On a host, only the user runs these:

- `h a [n] [playbook]`, or `h apply`: what `h test` does now.
- `h t`, or `h test`: runs the capability tests. Arguments go to pytest, such as `h t -k podman`.
- `h a 2 --test`: applies twice, then runs the tests if that succeeded.

Each run's output is also saved as `/var/log/ansible-pull/capability-tests-DATE.log`, beside the playbook's logs, where every user can read it and `systemd-tmpfiles` deletes it after 30 days. The log of a run with arguments, such as `-k podman`, is named `capability-tests-partial-DATE.log`, so that it is not taken for a full one. A test must not print secrets. `h logs` has to handle these logs, which have no report beside them.

In a VM, `vms/vm-test.py test VM` runs the same tests as `sean`, and `apply --test` runs them after applying.

### Health monitor

It reads the newest log of a full run of the tests, as one more source about the system's health, and reports failures with the log's date. It does not run the tests: it would test its own account, not `sean`'s, and its sandbox hides `/home/sean`. The `check-homelab-host` skill says how to read the log, so other agents do the same. An old log, or none, is not a problem by itself while the tests run only by hand.

### Left out

- **No `--disruptive` option or other markers** until a test needs one. A test that cannot work in a VM calls `pytest.skip` with the reason.
- **pytest-testinfra:** its README says that it is not actively maintained, and we mostly need to run commands.

### MONITORING.md

Most of it stays, since the health monitor uses it. Only checks that answer "can I do X?" move to tests, such as mounting a share in `network_storage`. The health monitor then learns of them from the log.

## Steps

### 0. Nightly runs use only committed files

Found while planning step 6: a new file in `callback_plugins/`, or changed bytecode in its `__pycache__`, ran as root in the nightly `ansible-pull`, which checks only for changed files. Both were confirmed in `desktop25-kde-vm` 2027-01-01.

- [x] `ansible-pull-check-repo` stops the service's run if any file is not committed, including files that Git ignores, except for a list of harmless ones. The service keeps Python's bytecode in a directory that only root can write to.
- [ ] After `h test 2` and a commit, check on each host that the next nightly run was not stopped by an ignored file that is missing from the list.

### 1. Rename the command

- [x] `h apply` and `h a` do what `h test` and `h t` do now, in `h`, its completion, and its logs' names, `apply-*` instead of `test-*`. Done 2027-01-01.
- [x] `h apply` stops if Git ignores a file that is not known to be harmless, and uses the service's private bytecode cache, for the same reason as in step 0. Done 2027-01-01.
- [x] `AGENTS.md`: the rule against applying a playbook to a real host, the commands, and the workflow. Also the `ansible_pull` role's README and `MONITORING.md`, and the other files that name `h test`.

### 2. First tests

- [x] `roles/conftest.py` and `roles/capabilities.py`, with the checks that other Python code has, and unit tests in `checks/tests/`. The helpers are not in `conftest.py`, since test files have to import them.
- [x] Tests for `podman` and `nextdns`.
- [x] `h t`, `h a --test`, `vm-test.py test`, and `vm-test.py apply --test`. `vm-test.py test` also fails for failed systemd units, after the tests have run.
- [x] The `python` role in `odroidh3plus.yml`.
- [x] In VMs, 2027-01-01: the whole playbook twice, with 0 changes the second time, and then the tests, in `desktop25-kde-vm` and `odroidh3plus-retroarch-vm`. Each capability broken on purpose made its test fail with a useful message. `sean` could use `uv` over SSH, without a desktop login. In a VM, DNS that goes around NextDNS still reaches it through the VM host, so breaking that test took another DNS server.
- [ ] On each other host, once it has pulled the new `h`: `h t`.
  - [x] desktop22, 2027-01-01: all 7 tests pass, with the real NFS server, and the agent user can read the log.
- [x] `AGENTS.md`: how to write a test, and when a role needs one.
- [x] The `check-homelab-host` skill reads the newest log. Checked in a VM with the health monitor's account and sandbox settings, but not with a real report.

### 3. The rest of the spike's list

- [x] `cli`: Neovim shows a type error from `ts_ls` in a TypeScript project, and a login shell starts without messages. On a new host, the Neovim test also waits for the first installation of the language servers.
- [x] `network_storage`: mounts, reads, and unmounts each share, unless it was already mounted. Workstation VMs get a stand-in NFS server, `vms/stand-ins/nfs-server.sh`, when they are bootstrapped. In a VM without it, the test is skipped.

Found on the way, and still to do:

- [ ] `odroidh3plus-retroarch-vm` fails `vm-test.py test` because of `systemd-modules-load.service`: the kernel rejects the key of the `xone_wired` module. `vms/kslauncher.toml` turns Secure Boot off for this reason, so check whether this VM was created before that.
- [ ] `desktop25-kde-vm`'s `playbook-applied` snapshot is too old for the whole playbook, since it lacks the Ansible collections in `/usr/share/ansible/collections`. Running `--role ansible_pull` first works around it. Take the snapshot again, as step 8e of the other plan says.

### 4. The agent user

`check-agent-user.sh` took 18 seconds in `desktop25-kde-vm`, 2027-01-01, so all of it cannot be part of `h t`. Instead of porting it:

- [x] `h t` has a few quick tests of what matters most: the agent user is refused `/home/sean`, `sudo`, and writing to `.git` in this repository.
- [x] The script stays as it is, for changes to the `agent_user` role.

### 5. More tests

- [x] The helper for tests that use root, the `as_root` fixture. Checked in a VM with the right password, a wrong one, and no terminal.
- [x] `h t` shows its slowest tests, so that it is clear what to prune.
- [x] The tests under "Next" below, in both VMs, 2027-01-01. Each feature that a VM has was broken on purpose, and its test then failed. The whole run took 4 seconds in `desktop25-kde-vm` and 9 in `odroidh3plus-retroarch-vm`, half of that Neovim. The first run on a new host took 30 to 50 seconds, while Emacs installed its packages.
- [ ] `h a 2 --test` on each other host.
  - [x] desktop22, 2027-01-01: all 24 tests pass in 6.9 seconds, including writing to the real shares, Syncthing, and Vulkan.
- Paused, 2027-01-01: these tests are enough for now. Add more when good candidates turn up, such as something that broke without a test noticing. About 3 seconds are left on desktop22, and "If there is time left" below has ideas.
- [ ] Add or update a test when a role changes.

### 6. Run them after the nightly ansible-pull

To decide once the tests have been reliable by hand for a while. It would show what an update or a pulled change broke by the next morning, and give the health monitor recent results.

Proposed:

- **When:** `ansible-pull.service` starts a separate `capability-tests.service` with `OnSuccess=`. A failed test then does not make the playbook's run look failed, and a failed or skipped run is not followed by tests.
- **Account:** `sean`, as with `h t`, and never root.
- **Only committed files:** it runs a fresh copy of the last commit, made with `git archive`, and not the working tree, since nobody reviews what runs at night and the agent user can edit the files. Step 0's check covers only the start of the playbook's run, and a file can change after it. The agent user cannot write to `.git`.
- **Failures:** a desktop notification, as `ansible-pull` sends, and the log. Nothing when all tests pass.

To think about:

- [ ] The timer is persistent, so after a night with the computer off, the tests run when `sean` starts working. Some tests may then get in the way, and need a way to say that they run only by hand.
- [ ] Which tests work with nobody logged in, apart from those that need root, which are skipped, such as on odroidh3plus or after a reboot.
- [ ] What a test does when the network or odroidh3plus is unavailable, as on a laptop away from home: fail, or skip with the reason.
- [ ] Whether every night is too often, and whether the health monitor should report it when the newest log is too old.

## Test ideas by priority

Add them from the top. Stop when `h t` takes 10 seconds on a workstation, not counting the time to type a password, or the first run after an installation. After that, a new test has to replace a slower or less useful one.

Each host runs only its own roles' tests, so odroidh3plus has a budget of its own.

### Next

Done:

- [x] `btrfs`: a file can be restored from the newest btrbk snapshot of `/home`, which needs root. `sean` can write to `/srv/s` and `/srv/u`, and read a file from the newest Snapper snapshot without `sudo`.
- [x] `syncthing`: each folder in `syncthing_folders` is shared, without errors or conflict copies, and a workstation is connected to the server. Skipped in a VM that is not paired.
- [x] `agent_user`: the three quick tests of step 4.
- [x] `libvirt`: `sean` can list VMs and use the three storage pools. It passes on a host that has no VMs.
- [x] `emacs`: starts with the real configuration, without errors or warnings. It does not touch the Emacs that is open, or its history.
- [x] `claude_code`: it and its ACP adapter start.
- [x] `nodejs`: in a login shell, `node`, `pnpm`, and `bun` each run something. `uv` needs no test, since `h t` runs on it.
- [x] `gaming`: Vulkan finds the graphics card. Skipped in a VM. Not the games disk, which no role sets up.
- [x] `network_storage`: the existing test also creates and deletes a file on each share.
- [x] `ansible_pull`: the repository can be reached over HTTPS without credentials.
- [x] On odroidh3plus, `nfs`: each share in `nfs_exports` is offered.
- [x] On odroidh3plus, `smb`: each share answers, and refuses a login without a password.
- [x] On odroidh3plus, `autologin`: `retrogaming` has a session on tty1.
- [x] On odroidh3plus, `retrogaming`: that user can read the ROM, BIOS, save, and media directories, and write to the one for saves. Needs root.

Not done:

- [ ] `onepassword`: `op` finds the account, and the SSH agent offers a key. To decide: no role sets up the SSH agent, `.bashrc` starts another one, and no VM has an account, so this can only be written and tried on a real host.

### If there is time left

They are quick, but less likely to break, or less important. The times are for the commands alone, measured once on desktop22 as the agent user, 2027-01-01:

- [ ] `cli`: `agg`, `pyroclear`, `resvg`, and `yazi` start. `locate` finds a file, and none below a `.git` directory. (0.1 s)
- [ ] `emacs`: `align-tables` aligns a table, and exits with status 3 for one that is too wide. (0.1 s)
- [ ] `fonts`: each font that Kitty, Emacs, and the desktop use is found. (0.1 s)
- [ ] `gui`: the printing system answers, and Kitty and Wayscriber start. (0.1 s)
- [ ] `python`: `ruff` and `ty` each report a mistake. (0.2 s)
- [ ] `gui`: Chrome loads a page without a window. (0.3 s)
- [ ] `antigravity`: it starts. (0.3 s)
- [ ] `dnf`: `sean` can search packages without `sudo`. (0.4 s)
- [ ] `rust`: `cargo` builds and runs a program. (0.5 s)
- [ ] `ansible_pull`: the installed Ansible accepts this host's playbook. (0.6 s)
- [ ] `podman`: a container resolves names, and writes to a mounted directory as `sean`. (0.5 s each)

### Left out

- **Too slow:** starting a VM, and what a VM can reach. Step 8f of the other plan checks the second by hand. Also Neovim in more languages and Eglot, at about a second each, every DNF repository, and a scan for Wi-Fi networks.
- **Needs another user's account, and a screen or a login:** RetroArch as `retrogaming`, and Codex as `ai-health-monitor`.
- **Needs something that is often missing:** `tailscale`, which is normally off, a Samba password, and a push to GitHub.
- **Covered elsewhere:** the libvirt hook, by `check-agent-user.sh`. What `dnf_automatic` and `ai_health_monitor` do, by `MONITORING.md`.
- **Unreliable:** whether Zoom finds its libraries. `ldd` reports a failure for an installation that may be fine.
- **Unlikely to break by themselves:** a package from `rpm_fusion`, the bash completions, `h logs`, and the kernel modules for controllers.
