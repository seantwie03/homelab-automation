# Node.js

Pins [Node.js](https://nodejs.org/en), with its npm, [pnpm](https://pnpm.io/), and [Bun](https://bun.sh/) for every user in `/etc/mise/conf.d/nodejs.toml` through the `mise` role's `install` entry point, and installs them with mise into the home directory of the user named in `user`. The role depends on `mise`, which installs mise and puts each user's shims on `PATH`, in login shells and in the desktop session. Root has no Node.js.

These versions serve every directory that names no other, including the language servers that Mason installs for Neovim and Emacs, most of which run on `node`.

## Projects

A project's `.nvmrc`, `.node-version`, or `mise.toml` selects its Node.js version. A partial version, such as `24`, matches any installed 24.x release. mise does not install a missing version on its own: run `mise install` in the project. Until then, `node` fails there.

The language servers that run on `node` follow the same rule, since mise picks the version from the directory a server starts in, and Emacs and Neovim start servers in the project's root.

`npm install -g` installs into the active Node.js version's directory, so a newer Node.js starts without those packages. Prefer a project dependency, or `npx`.

## Completions

The `mise` role writes a one-line loader in `/usr/local/share/bash-completion/completions/` for each of `node`, `npm`, `pnpm`, and `bun`, such as `source <(npm completion 2>/dev/null)`. bash-completion runs it the first time the command is completed in a shell.

## Role Variables

- `nodejs_tools`: list of mise tool entries (`name`, `version`, and `completions`), matching the `mise_tools` schema in `roles/runtimes/mise/meta/argument_specs.yml`. Defines the default versions every user gets outside a project that names its own.

`user`, from the playbook, names the user the role installs them for.

## Updating

`mise latest node@24`, `mise latest pnpm`, and `mise latest bun` print the newest versions. Before raising a major version, check what the projects that rely on the defaults require, such as `engines` and `packageManager` in their `package.json`.
