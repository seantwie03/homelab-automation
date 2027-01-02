# Ansible Pull Job

Configure Systemd Timer to recurrently run `ansible-pull`. Also installs Homelab Management (`h`) script

This role configures a recurring job. The job runs `ansible-pull` to clone the playbook to `/opt/homelab-automation`.

The Systemd Service name is `ansible-pull`. It is hardcoded in several places.

`ansible-pull.timer` runs the service daily at 03:00. It is persistent, so a run missed while the host was off or asleep starts after the next boot or wake. Starting the timer does not start a run by itself.

While a run is in progress, the service holds a `systemd-inhibit` sleep lock in block mode. Suspend requests from the menu, the suspend key, or an idle timeout are refused, or prompt for an administrator password, until the run finishes. Without the lock, a run frozen by suspend continues on resume before the network is back, and its next download fails. Closing a laptop lid still suspends, because logind's default `LidSwitchIgnoreInhibited=yes` ignores the lock.

## Only Committed Files

The service runs as root, and the agent user can write to the repository. `ansible-pull-check-repo` therefore stops the run, before Ansible starts, if the repository has files that are not in the last commit: changed, new, or ignored by Git. `ansible-pull` itself stops only for changed files, and would load a new plugin in `callback_plugins/` as root. The log and the notification say so, and the next run after a commit works again.

The script lists the ignored files that are harmless, such as `.ruff_cache` and `machine-specific.conf`. Add to that list only what Ansible never loads. Python's bytecode is harmless because the service keeps its own in `/var/cache/ansible-pull`.

The check happens once, at the start. It does not notice a file that is added while the run is in progress. `h apply` is for changes that are not committed yet, so it checks only for files that Git ignores, which a review would not show.

## Logs and Reports

Each run has two files in `/var/log/ansible-pull`, with the same name. Every user can read them.

- **`.log`** is everything that `ansible-pull` printed, for reading.
- **`.jsonl`** is a report for programs, one JSON object per line, written by the callback plugin `callback_plugins/run_report.py`. It has the whole result of each task that ran, the name of each skipped one, and the totals in its last line. A run that stopped before it finished has no totals. One that failed in the `git` step, before the playbook started, has no report.

Runs of the service are named `ansible-pull-DATE`, and those of `h apply` are named `apply-DATE`. `systemd-tmpfiles` deletes both files 30 days after they were last written.

A task that handles a secret needs `no_log: true`, or the secret is in the report.

## Applying with h

`h apply [n] [playbook] [--test]` runs a playbook from the working directory, `n` times. It stops at the first run that fails, and exits with that run's status. At the end, it prints the summaries of all runs together. With an `n` of 2 or more, it also exits with an error if the last run still changed something, so `h apply 2 && h commit` commits only what a second run leaves alone. Suspend is blocked during a run, as it is for the service. With `--test`, it runs the capability tests afterwards, unless a run failed.

`h logs [n]` opens the same summary for the newest `n` runs, and then their logs. It includes the capability tests.

## Capability Tests

`h test` runs the `test_capabilities.py` of each role in this host's playbook, as the user who starts it. They check what that user can do, such as running a rootless container. Arguments go to pytest: `h test -k podman` runs the tests with that name, and `h test system/btrfs` those of one role.

- **pytest:** Fedora's, from the `python3-pytest` package, which this role installs. It is not the one in `pyproject.toml` and `uv.lock`; see below.
- **Root:** a few tests use `sudo`, such as restoring a file from a snapshot. If one of them is among the chosen tests, `h test` asks for the password before the first test. Without a terminal or the right password, they are skipped.
- **Time:** below 10 seconds on a workstation, except the first run on a new host, when Emacs and Neovim install their packages. The three slowest tests are listed at the end.
- **Log:** `/var/log/ansible-pull/capability-tests-DATE.log`, or `capability-tests-partial-DATE.log` for a run with arguments, which may have left out tests. Every user can read it, so a test must not print secrets.

`AGENTS.md` describes how to write a test.

### Which pytest

Two versions of pytest are used in this repository:

- **Capability tests** run on Fedora's `/usr/bin/pytest`, with the system's Python and PyYAML, and the settings in `roles/pytest.ini`. Nothing in `pyproject.toml` or `uv.lock` applies, so a test can import only the standard library, pytest, PyYAML, and `capabilities`.
- **Unit tests**, which `mise run check` runs, use the pytest in `uv.lock`, with the settings in `pyproject.toml`. They also cover `roles/conftest.py` and `roles/capabilities.py`, which therefore have to work with both versions.

Fedora's version may be older, and differ between hosts on different Fedora releases. `rpm -q python3-pytest` shows it. Before using a recent pytest feature in a capability test, check that this version has it. The type checker does not notice, since it sees the one in `uv.lock`.

The reason is that the tests should depend on as little as possible of what they test. With Fedora's package, they need neither mise, `uv`, nor a download, any of which may be what broke after an upgrade or a reinstall.

### How it works

- **Choosing tests:** `roles/conftest.py` reads the roles in `$(hostname --short).yml` and their dependencies in `meta/main.yml`, and ignores the tests of all other roles. Without a playbook for the host, it fails rather than running nothing. For the same reason, `h apply OTHER.yml --test` is refused: the tests would be those of this host's playbook.
- **Variables:** the `role_vars` fixture combines the role's defaults, the play's variables, the role's `vars/main.yml`, and the variables beside the role in the playbook, in Ansible's order of precedence. It does not resolve Jinja, and refuses a value that contains it, since a test would otherwise use the template's text.
- **Commands:** `run`, `refused`, and `as_root` in `roles/capabilities.py` stop a command after its time limit, and show its output when the test fails.
- **`sudo`:** it remembers the password for one terminal and session, so commands for root run in the terminal's own session. All others get a session without a terminal, and cannot ask for anything.
- **Bytecode:** Python's is kept in `~/.cache/homelab-automation`, and not in the repository, where the agent user could change it without Git showing it.

## Notification

After each run of the service, `ansible-pull-notify.sh` tells the desktop user how it ended, from the report. It names the task that failed.

## Role Variables

`ansible_pull_path`: The path to the `ansible-pull` executable. Will be different depending on installation method.

`homelab_ansible_repo_url`: URL to remote repository.

`homelab_ansible_repo_git`: The HTTPS URL that `ansible-pull` clones and pulls.

`homelab_ansible_repo_git_ssh`: The SSH URL that `h commit` pushes to.

`playbook_path`: Do not change this. Default is: `/opt/homelab-automation`

`ansible_pip_version`: The minimum patch version of the `ansible-core` pip package to install (e.g. `2.22.1`). The role pins to the minor version using `~=`, so patch updates apply automatically on every run. To adopt a new minor version, bump the `X.Y` portion of this variable.

`ansible_lint_pip_version`: Same pinning behavior as `ansible_pip_version`, but for `ansible-lint`.

`editorconfig_checker_pip_version`: Same pinning behavior as `ansible_pip_version`, but for `editorconfig-checker`.

`ansible_pull_collections_dir`: Where the Ansible collections are installed. Default is: `/usr/share/ansible/collections`

## Ansible Version Management

This role manages the `ansible-core`, `ansible-lint`, and `editorconfig-checker` pip packages using a minor-version pin (`~=X.Y.0`). This means:

- Patch updates (e.g. `2.22.1` → `2.22.2`) are applied automatically on every ansible-pull run.
- Minor and major upgrades require a deliberate change to `ansible_pip_version`, `ansible_lint_pip_version`, or `editorconfig_checker_pip_version` in `defaults/main.yml`.

## Ansible Collections

The role installs the collections that `collections/requirements.yml` pins in `/usr/share/ansible/collections`, for root and every other user. `ansible.cfg` uses only that directory, so copies in a user's `~/.ansible/collections` are ignored. Each run compares the installed versions with the pinned ones on the host itself, and contacts Ansible Galaxy only when a collection is missing or has another version. Pin the dependencies of a collection in that file too: otherwise Ansible Galaxy leaves out one that root already has in another directory.

## Dependencies

`ansible-pull` must be installed on the managed host before the first run.
The role depends on `podman` because it is used in some agent skill wrappers.

### Bootstrap

```sh
sudo dnf install python3-pip
sudo python3 -m pip install ansible ansible-lint editorconfig-checker
```

Ansible is installed via `pip` instead of `dnf` because the Fedora-packaged `ansible` does not include `ansible-pull`. `pip` is run with `sudo` because `ansible-pull` must be available system-wide for the root-owned systemd timer. After the first successful run, this role takes over version management.

## Example Playbook

```yml
---
- name: Configure workstation
  hosts: localhost
  connection: local
  become: true
  roles:
    - role: ansible_pull
      vars:
        ansible_pull_path: /usr/local/bin/ansible-pull
        homelab_ansible_repo_url: https://github.com/your_username/your_reponame
        homelab_ansible_repo_git: git@github.com:your_username/your_reponame.git
```
