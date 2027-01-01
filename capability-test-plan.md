# Capability test plan

Written 2027-01-01, and simplified the same day. It replaces the capability test items of steps 8a, 8d, and 8e in [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md).

## Goal

A capability test answers "can I do X?": run a rootless container, resolve a name through NextDNS, mount a share without `sudo`. Run the tests after a change, an upgrade, or a reinstall.

- The same tests run in the VMs and on the real hosts.
- Adding a test means adding a function to a file in the role.
- A host runs only the tests of the roles in its playbook, including dependencies.
- Each test decides whether it may change a real host. There is no general rule.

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

- **Choosing tests:** `conftest.py` lists the roles of `$(hostname --short).yml` with `ansible-playbook --list-tasks`, as the `check-homelab-host` skill does, and skips the files of all other roles. If it cannot list them, it fails, rather than running nothing.
- **Account:** tests run as the user who starts them, `sean`, not as root. A test about the agent user uses `agent-run`.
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
- [ ] On each host: `h t 2` once more, since the installed `h` is still the old one, and then `h t`. Check that the agent user can read the log.
- [x] `AGENTS.md`: how to write a test, and when a role needs one.
- [x] The `check-homelab-host` skill reads the newest log. Checked in a VM with the health monitor's account and sandbox settings, but not with a real report.

### 3. The rest of the spike's list

- [x] `cli`: Neovim shows a type error from `ts_ls` in a TypeScript project, and a login shell starts without messages. On a new host, the Neovim test also waits for the first installation of the language servers.
- [x] `network_storage`: mounts, reads, and unmounts each share, unless it was already mounted. Workstation VMs get a stand-in NFS server, `vms/stand-ins/nfs-server.sh`, when they are bootstrapped. In a VM without it, the test is skipped.

Found on the way, and still to do:

- [ ] `odroidh3plus-retroarch-vm` fails `vm-test.py test` because of `systemd-modules-load.service`: the kernel rejects the key of the `xone_wired` module. `vms/kslauncher.toml` turns Secure Boot off for this reason, so check whether this VM was created before that.
- [ ] `desktop25-kde-vm`'s `playbook-applied` snapshot is too old for the whole playbook, since it lacks the Ansible collections in `/usr/share/ansible/collections`. Running `--role ansible_pull` first works around it. Take the snapshot again, as step 8e of the other plan says.

### 4. Port `check-agent-user.sh`

- [ ] Port it section by section, and keep the script until the port has passed on a real host. It is the hardest case, with terminals, signals, a virtual desktop, and VMs.
- [ ] Break the isolation, the default ACL, and `agent-run` on purpose, as was done for the script.
- [ ] Delete the script, and update the role's README and `MONITORING.md`.

### 5. The other roles

- [ ] Add a test when a role changes. Before the desktops' reinstall, add those for what would hurt most if it did not work, such as `syncthing`, `onepassword`, `libvirt`, and `gaming`.
- [ ] Turn what can be automated of step 7b's hardware checks into tests, such as `vainfo` and `nvidia-smi`.

### 6. Run them after the nightly ansible-pull

To decide once the tests have been reliable by hand for a while. It would show what an update or a pulled change broke by the next morning, and give the health monitor recent results.

Proposed:

- **When:** `ansible-pull.service` starts a separate `capability-tests.service` with `OnSuccess=`. A failed test then does not make the playbook's run look failed, and a failed or skipped run is not followed by tests.
- **Account:** `sean`, as with `h t`, and never root.
- **Only committed files:** it runs a fresh copy of the last commit, made with `git archive`, and not the working tree, since nobody reviews what runs at night and the agent user can edit the files. Step 0's check covers only the start of the playbook's run, and a file can change after it. The agent user cannot write to `.git`.
- **Failures:** a desktop notification, as `ansible-pull` sends, and the log. Nothing when all tests pass.

To think about:

- [ ] The timer is persistent, so after a night with the computer off, the tests run when `sean` starts working. Some tests may then get in the way, and need a way to say that they run only by hand.
- [ ] Which tests work with nobody logged in, such as on odroidh3plus or after a reboot.
- [ ] What a test does when the network or odroidh3plus is unavailable, as on a laptop away from home: fail, or skip with the reason.
- [ ] Whether every night is too often, and whether the health monitor should report it when the newest log is too old.
