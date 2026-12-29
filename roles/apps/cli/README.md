# CLI

Install and configure CLI environment for user specified in `user` variable.

The role depends on the Node.js and .NET runtime roles: Neovim plugins use Node.js, and Mason requires `dotnet` to install the Roslyn language server.

## git

The role sets `url.git@github.com:.pushInsteadOf https://github.com/` in the user's `~/.gitconfig`. ansible-pull resets the origin of `/opt/homelab-automation` to its HTTPS URL on every run, so pulls stay anonymous over HTTPS while pushes, such as `h c`, go over SSH.

## Release builds

`agg`, `pyroclear`, `resvg`, and `yazi` are installed for every user from their GitHub releases, through `pinned_install`. `cli_versioned_tools` in `vars/main.yml` pins their versions, and its comment shows how to update them.

## pyroclear

pyroclear comes from `seantwie03/pyroclear`, a fork of `shreyanth-sureshkrishnaa/pyroclear` that adds the `wave`, `vortex`, `explosion`, and `random` effects. The fork's release workflow builds a static binary for each version tag.

The role links `dotfiles/pyroclear` to `~/.config/pyroclear`. Its `config.toml` picks a random effect, sets no palette so that each effect uses its own colors, and holds settings tuned for presentations. pyroclear saves options such as `--color`, `--effect`, and `--random` to that file unless `--no-save` is given, which changes the repository.

kitty-demo runs `pyroclear --no-save` at section changes during live demonstrations, and falls back to a plain `clear` without it. Before raising pyroclear's version, confirm that `--no-save` and the `[animation]` keys in `config.toml` still behave the same.
