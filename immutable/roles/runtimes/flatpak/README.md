# Flatpak

Configures Flatpak for graphical applications. Flatpak itself comes from the image: the base image ships it, with only Fedora's own remote.

This role adds the Flathub system remote, creates `/var/lib/flatpak/overrides` so other roles can manage system-wide Flatpak permissions, and installs Flatseal when `is_graphical_system` is true. It uses `community.general`'s `flatpak_remote` and `flatpak` modules, from the collection the image installs.

## Installing apps

Roles that install Flatpak apps depend on this role, so Flathub is added first, and include its `install` entry point with the apps' Flathub IDs:

```yaml
- name: graphical apps are installed from flathub
  ansible.builtin.include_role:
    name: flatpak
    tasks_from: install
  vars:
    flatpak_apps: [org.mozilla.firefox, org.kde.haruna]
```

It installs the missing apps as system Flatpaks, in `/var/lib/flatpak`, with one `flatpak install`, which also installs the runtimes they need. Taking an app out of a list does not uninstall it; run `flatpak uninstall --system <id>`, then `flatpak uninstall --system --unused` for runtimes nothing uses any more.

Apps are not pinned. Flathub keeps only a few weeks of each app's builds, so a pinned build would soon be impossible to install, and apps bundle libraries, such as codecs, that need their updates. Discover's notifier, which the image starts at login, offers Flatpak updates with the image's, and `flatpak update` applies them from a terminal.

## Tests

imgman's test runs pass `flatpak_apps` as an empty list in extra variables, which override every role's list, so they install no Flatpak apps, Flatseal included: the apps and their runtimes would download gigabytes into every fresh VM. The tests still add Flathub, which checks that the VM reaches it, and still run the module, which then installs nothing.
