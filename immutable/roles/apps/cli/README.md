# CLI

Installs and configures the command-line environment for the user named in the `user` variable: everyday tools, Neovim, Emacs, the bash dotfiles, and `locate`.

The role depends on the Node.js and .NET runtime roles. Neovim plugins use Node.js, and Mason requires `dotnet` to install the Roslyn language server.

## Release builds in `/usr/local`

Tools with release builds are pinned downloads, as D4 in `immutable/docs/architecture.md` describes, which the `pinned_install` role installs from `cli_pinned_tools` in `vars/main.yml`. Its README describes the layout under `/usr/local`, the `current` link, which old versions stay, and each field.

| Tool          | Commands      |
|---------------|---------------|
| `gh`          | `gh`          |
| `neovim`      | `nvim`, `vim` |
| `tree-sitter` | `tree-sitter` |
| `asciinema`   | `asciinema`   |
| `agg`         | `agg`         |
| `yazi`        | `yazi`, `ya`  |
| `pyroclear`   | `pyroclear`   |
| `pandoc`      | `pandoc`      |

Neovim's desktop entry, icon, and man page, and gh's man pages, through a glob, are linked into `/usr/local/share` through `pinned_install`'s `integration_links`, so the desktop's application menu lists Neovim, which opens in a terminal, and `man nvim` and `man gh-pr-create` work.

Each tool's bash completion is installed with it, where it has one: a file the release ships, for `yazi` and `ya`, or one the tool generates, for `gh` and `tree-sitter`. Neovim, `asciinema`, `agg`, and pyroclear have none.

To update a tool, change its version and URL together in `cli_pinned_tools`, and take the new checksum from GitHub's digest of the release asset, as the comment there shows.

## Image requirements

The image provides the Fedora packages the role needs: `git`, `tree`, `bind-utils`, `wl-clipboard`, and ImageMagick from the base image, and `gcc`, `inotify-tools`, `plocate`, `fd`, `bat`, `ripgrep`, `fzf`, and Emacs from `images/scripts/base.sh`. `fd`, `bat`, `ripgrep`, and `fzf` are fine at whatever version Fedora packages, and their packages ship their bash completions. fzf's is in `/etc/bash_completion.d`, so it loads when the shell starts and its `**` trigger completes other commands' arguments. The role rebuilds `bat`'s cache on every run, so it matches the `bat` each image build brings. `gcc` compiles Neovim's tree-sitter parsers, and Neovim's LSP client watches files with `inotifywait`.

## Emacs

Emacs comes from the image, since GNU publishes no Linux build of it. Pandoc, which it previews and exports documents with, is a pinned release in `/usr/local` like the other tools, there only for Emacs: drop it from `cli_pinned_tools` once the Emacs configuration stops using it. The role configures Emacs: it links `early-init.el`, `init.el`, `scripts`, and `tests` from `dotfiles/emacs` into `~/.config/emacs`, where Emacs also keeps the packages, caches, and history it generates, outside the repository. Emacs finds Neovim's Mason language servers and tree-sitter parsers through `dotfiles/emacs/init.el`.

It also installs `~/.local/share/applications/emacs.desktop`, which replaces the image's entry of the same name for the user, so taskbar pins and file associations still use it. It runs `emacsclient --alternate-editor= --create-frame`, so every launch opens a frame on the running Emacs server and starts the daemon if none is running; the daemon stops when its last frame closes (`server-stop-automatically` in `init.el`). The bash `em` and `emg` functions work the same way. The role installs it on every host, since it does nothing without a desktop. Compare it with `/usr/share/applications/emacs.desktop` after a major Emacs update, since it replaces the whole entry.

## Dotfiles

The role links `dotfiles/bash/*` into the home directory, replacing the files a new home directory starts with, and links `dotfiles/nvim`, `dotfiles/bat`, and `dotfiles/asciinema` into `~/.config`. It also puts `~/.local/bin`, where tools that update themselves install, on the desktop session's `PATH` through `~/.config/environment.d/50-local-bin.conf`; the bash dotfiles put it on shells' `PATH`.

## pyroclear

pyroclear comes from `seantwie03/pyroclear`, a fork of `shreyanth-sureshkrishnaa/pyroclear` that adds the `wave`, `vortex`, `explosion`, and `random` effects of upstream's PR 16, which its author did not offer for merging. Upstream publishes no binaries, so the fork's release workflow builds a static musl binary for each version tag, which `pinned_install` installs like the other tools.

kitty-demo uses it to burn the screen away at section changes during live demonstrations, and falls back to a plain `clear` without it. Before raising its version in `vars/main.yml`, confirm that `--random`, `--no-save`, and the `[animation]` keys in kitty-demo's `kittydemo/config/pyroclear/config.toml` still behave the same, since kitty-demo depends on all three.
