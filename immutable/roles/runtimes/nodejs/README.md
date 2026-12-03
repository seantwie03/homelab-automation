# Node.js

Pins Node.js, `bun`, and `pnpm` for every user in `/etc/mise/conf.d/nodejs.toml`, and installs them with mise into the home directory of the user named in the `user` variable. The role depends on the `mise` role, which installs mise and puts each user's shims on `PATH`, in login shells and in the desktop session.

A project's `.nvmrc`, `.node-version`, or `mise.toml` selects another version. mise does not install it on its own: run `mise install` in the project, as any user who works there. Outside a project, every user gets the versions this role pins.

`pnpm` is a mise tool, not corepack's: corepack's `pnpm` exists only in the Node.js versions that bundle corepack, and Node.js 25 and later do not.

mise checks Node.js against its GPG-signed `SHASUMS256.txt`, `pnpm` against its GitHub attestations, and `bun` against the `SHASUMS256.txt` of its release.

## Completions

Each of `node`, `npm`, `pnpm`, and `bun` has a one-line loader in `/usr/local/share/bash-completion/completions/`, such as `source <(npm completion 2>/dev/null)`. bash-completion runs it the first time the command is completed in a shell, so the completion comes from whichever version is active in the current directory. In a project whose version is not installed, the loader loads nothing, and bash-completion tries again on the next completion.

## Role Variables

- `nodejs_version`, `bun_version`, `pnpm_version`: the versions every user gets outside a project that names its own.

`user`, from the playbook, names the user the role installs them for.

## Standard Fedora

Works unchanged: it writes only under `/etc` and `/usr/local`, and into the user's home directory.
