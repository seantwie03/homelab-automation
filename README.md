# Homelab Automation

Hello,

You've found my homelab-automation repository. It is pretty specific to my workflows, but I've made it open-source because there may be some concepts or ideas that could be useful for others.

## Automation Workflow

This automation workflow is built around [Ansible](https://ansible.readthedocs.io/) and [ansible-pull](https://docs.ansible.com/ansible/latest/cli/ansible-pull.html). In a typical Ansible setup, you install Ansible on a single **Control Node**, which then runs [Ansible Playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_intro.html) against **Managed Hosts** to configure them as desired.

However, this approach assumes that Managed Hosts are always online and accessible, which isn’t the case for most homelab workstations (desktops and laptop are often asleep, powered off, or on a different network). This is where ansible-pull excels.

With `ansible-pull`, you install Ansible on each Managed Host. Each host then pulls the latest version of a repository (like this one) and applies the configuration to itself. Combine this with a scheduled job and you can ensure that even intermittently available machines stay up to date with configuration changes.

## Getting Started

To get started, install the required packages and run `ansible-pull` as follows:

**Note:** The command below (along with many other things in this repository) has only been tested on Fedora and/or a recent version of an Enterprise Linux distribution (RHEL9+).

```sh
rm ~/.bashrc # Remove existing bashrc
sudo dnf install python3-libdnf5 python3-pip git wget hostname
sudo python3 -m pip install ansible-core
sudo git clone https://github.com/seantwie03/homelab-automation.git /opt/homelab-automation
sudo ansible-galaxy collection install -r /opt/homelab-automation/collections/requirements.yml -p /usr/share/ansible/collections
sudo ansible-pull \
    --limit localhost \
    --directory /opt/homelab-automation \
    --url https://github.com/seantwie03/homelab-automation.git \
    $(hostname --short).yml
```

Notice that the command above installs `ansible-core` via `pip` rather than `dnf` to get a newer version than what ships with Fedora. The commands above run with `sudo` because `ansible-pull` must be installed system-wide for the persistent systemd-timer that runs as root. Collections are installed in `/usr/share/ansible/collections`, where root and every other user can read them.

After the first successful run, the `ansible_pull` role takes over version management. It keeps `ansible-core` pinned to a minor version using pip's compatible release operator (`~=`), so patch updates apply automatically on every ansible-pull run. To adopt a new minor version, bump `ansible_pip_version` in `roles/system/ansible_pull/defaults/main.yml`. It also installs the versions of the collections that `collections/requirements.yml` pins.

The `dnf_automatic` role applies all system package updates weekly on odroidh3plus. It runs after `ansible-pull` completes and sends a desktop notification with the number of upgraded packages; on headless systems with no active user session, the notification is silently skipped. The workstations take updates from Plasma Discover instead, installed at the next reboot, as `docs/guides/kde/kde.org` sets up.

### Use SSH for `git` operations

Ansible pull needs to use https because the playbook itself install the password manager. Pulling a public repo via https works fine without authentication. This means it can be used in scripts and services as well. The problem is, everytime the `ansible-pull` service runs it will set the git origin to https:... instead of `ssh`. The `cli` role fixes this by setting `url.git@github.com:.pushInsteadOf` in `~/.gitconfig`, so pushes go over SSH while pulls stay on HTTPS.

## WiFi Setup (Optional)

The steps above require internet connectivity. On a fresh system with a WiFi-only connection, set up WiFi manually before running anything else:

If the laptop you are installing does not have an ethernet port, plug in a dongle or docking station, then connect ethernet. If that is not available, you may need to load the Installation Media, connect to WiFi, chroot into your fedora install, then do the steps below.

```sh
sudo dnf install iwlwifi-mvm-firmware # Only if intel-based wifi
sudo dnf install NetworkManager-wifi wpa_supplicant NetworkManager-tui
reboot
nmcli dev wifi connect "YourSSID" --ask
```

## Dotfiles

Since this repository is going to be cloned on every host (via ansible-pull) I add [my dotfiles](./dotfiles) in this repository. Then each role will symlink the relevant dotfiles subdirectory to the correct location on the system (usually ~/.config/...). The benefit to this approach is that I can see my changes right away. If I want to edit my neovim configuration, I can edit ~/.config/nvim/init.lua like normal. Any changes I make will be instantly applied like normal. Once I have tested the change I can cd to my /opt/homelab_automation and commit the changes. Then, those changes will be applied to every host in my homelab next time the ansible-pull service runs.

## Public Documentation

The checked-in [`docs/`](./docs) directory contains public homelab documentation. Keep private documentation outside this repository.

## The `h` Management Script

The `ansible_pull` role installs a script called `h` (for "homelab") that wraps
common automation tasks. With no subcommand, it shows
`ansible-pull.service` status.

**Subcommands (`h <sub>`):**

| Subcommand                    | Description                                                                                        |
|-------------------------------|----------------------------------------------------------------------------------------------------|
| `e` / `edit`                  | Open `$EDITOR` in `/opt/homelab-automation`                                                        |
| `c` / `commit`                | `git add . && git commit -m <ISO timestamp> && git push`                                           |
| `g` / `git [args]`            | Run any git command in the automation dir (default: `git status`)                                  |
| `l` / `logs [n]`              | Open a summary and the last `n` ansible-pull logs (default: 1)                                     |
| `r` / `run`                   | `sudo systemctl start ansible-pull.service`                                                        |
| `t` / `test [playbook]`       | Run ansible-pull with `--force` (ignores dirty working dir); defaults to `$(hostname --short).yml` |
| `j` / `job [enable\|disable]` | Enable/disable `ansible-pull.timer`; default shows timer status                                    |

## YAML Code Formatting

YAML files contain only `---` on the first line and an empty line at the end.

Try to name tasks as if starting with the word Ensure for example: 'Ensure btrbk is installed'. When doing this nearly every tasks starts with 'Ensure ...' which means the word Ensure is essentially line noise so omit it. Task names are entirely lowercase unless the task name contains a ENVIRONMENT_VARIABLE or other case-sensitive name where.

- Good: 'btrbk is installed'
- Bad: 'Ensure btrbk is installed'
- Good: 'btrbk.timer is enabled and started'
- Bad: 'Ensure btrbk.timer is enabled and started'
- Good: 'btrbk is configured'
- Bad: 'Template btrbk configuration file'
- Good: 'btrbk snapshot subvolume exists'
- Bad: 'Create btrbk snapshot subvolume'

When specifying file modes use octal notation without quotes.

- Good: 0755
- Bad: '0755'
- Bad: 755

Prefer generic modules like `package` and `service` instead of specific modules like `dnf` and `systemd`.
