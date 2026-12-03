# Core

Publishes `is_graphical_system`, which is true when the host's default systemd
target is `graphical.target`. Other roles use this fact to gate
graphical-only configuration.

The baseline utilities this role installs on traditional hosts, such as
downloader and archive tools, `usbutils`, `kitty-terminfo`, and Intel CPU
microcode, come from the image instead. The base image ships most of them, and
`images/scripts/base.sh` adds the rest.

It also keeps the user's home directory, `/home/<user>`, at mode `0700`, owned by the user, as Fedora creates it. Roles create the directories they need inside it with `0700` too, so a home's contents stay private even if the home directory is ever opened to other users.
