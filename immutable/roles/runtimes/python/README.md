# Python

Pins `uv`, `ruff`, and `ty` for every user in `/etc/mise/conf.d/python.toml`, and installs them with mise into the home directory of the user named in the `user` variable. The role depends on the `mise` role, which installs mise and puts each user's shims on `PATH`, in login shells and in the desktop session. mise installs each tool from its GitHub release, verified through the aqua registry's checksums and attestations.

- `uv` manages Python itself: each project's interpreter, virtual environment, and dependencies, and the environment of a one-off script that declares its dependencies in a PEP 723 `# /// script` block, as `uv add --script` writes it.
- `ruff` formats and lints, and `ty` type-checks, in any directory, so a one-off script needs no project. Neovim and Emacs run Mason's `ty` as their language server, so the editors behave the same on hosts without mise.

A project's `mise.toml` can pin other versions of these tools. Python's own version comes from the project, through uv, not from mise.

## Completions

Each of `uv`, `uvx`, `ruff`, and `ty` has a one-line loader in `/usr/local/share/bash-completion/completions/`, such as `source <(ruff generate-shell-completion bash 2>/dev/null)`, which bash-completion runs the first time the command is completed in a shell.

## Role Variables

- `uv_version`, `ruff_version`, `ty_version`: the versions every user gets outside a project that names its own.

`user`, from the playbook, names the user the role installs them for.

## Standard Fedora

Works unchanged: it writes only under `/etc` and `/usr/local`, and into the user's home directory.
