# Ansible Pull Job

Configure Systemd Timer to recurrently run `ansible-pull`. Also installs Homelab Management (`h`) script

This role configures a recurring job. The job runs `ansible-pull` to clone the playbook to `/opt/homelab-automation`.

The Systemd Service name is `ansible-pull`. It is hardcoded in several places.

`ansible-pull.timer` runs the service daily at 03:00. It is persistent, so a run missed while the host was off or asleep starts after the next boot or wake. Starting the timer does not start a run by itself.

While a run is in progress, the service holds a `systemd-inhibit` sleep lock in block mode. Suspend requests from the menu, the suspend key, or an idle timeout are refused, or prompt for an administrator password, until the run finishes. Without the lock, a run frozen by suspend continues on resume before the network is back, and its next download fails. Closing a laptop lid still suspends, because logind's default `LidSwitchIgnoreInhibited=yes` ignores the lock.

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
