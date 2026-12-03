# Flatpak

Configures Flatpak for graphical applications. Flatpak itself comes from the image: the base image ships it, with only Fedora's own remote.

This role adds the Flathub system remote, creates `/var/lib/flatpak/overrides` so other roles can manage system-wide Flatpak permissions, and installs Flatseal when `is_graphical_system` is true. It runs the `flatpak` command, because the image's Ansible collections do not include `community.general`'s Flatpak modules.

Roles that install Flatpak applications should depend on this role instead of
configuring Flathub themselves.
