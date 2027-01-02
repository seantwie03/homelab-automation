# Python

Pins `uv`, `ruff`, and `ty` for every user in `/etc/mise/conf.d/python.toml` through the `mise` role's `install` entry point, installs them with mise into the home directory of the user named in `user`, and removes the Fedora `uv`, `ruff`, and `ty` packages so mise's shims are the single source. The role depends on `mise`, which installs mise and puts each user's shims on `PATH`, in login shells and in the desktop session. mise installs each tool from its GitHub release, verified through the aqua registry's checksums and attestations.

- `uv` manages Python itself: each project's interpreter, virtual environment, and dependencies, and the environment of a one-off script that declares its dependencies in a PEP 723 `# /// script` block, as `uv add --script` writes it.
- `ruff` formats and lints, and `ty` type-checks, in any directory, so a one-off script needs no project. Neovim and Emacs run Mason's `ty` as their language server, so the editors behave the same on hosts without mise.
- `pytest` is not among these tools, since it imports the code that it tests, and so needs that code's dependencies in its own environment. For a script without a project, run `uv run --with pytest --with DEPENDENCY pytest test_script.py`. The capability tests use Fedora's pytest instead, as the `ansible_pull` role's README explains.
- Inside a Python project, run project-pinned tools and scripts with `uv run ...` or `mise run ...` rather than auto-activating `.venv` in interactive shells.

A project's `mise.toml` can pin other versions of these tools. Python's own version comes from the project, through uv, not from mise.

## Completions

The `mise` role's `install` entry point writes a one-line loader in `/usr/local/share/bash-completion/completions/` for each completion declared in `python_tools` (`uv`, `uvx`, `ruff`, and `ty`), such as `source <(ruff generate-shell-completion bash 2>/dev/null)`. bash-completion runs it the first time the command is completed in a shell.

## Role Variables

- `python_tools`: list of mise tool entries (`name`, `version`, and `completions`), matching the `mise_tools` schema in `roles/runtimes/mise/meta/argument_specs.yml`. Defines the default versions every user gets outside a project that names its own.

`user`, from the playbook, names the user the role installs them for.
