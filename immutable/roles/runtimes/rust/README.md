# Rust

Pins the Rust toolchain for every user in `/etc/mise/conf.d/rust.toml`, with the `minimal` profile plus `clippy` and `rust-src`, and installs it with mise into the home directory of the user named in the `user` variable. mise installs rustup into `~/.cargo/bin` and the toolchain through it, into `~/.rustup`, and makes it rustup's default. The role depends on the `mise` role, which installs mise and puts each user's shims on `PATH`.

A project's `rust-toolchain.toml` selects another toolchain, in shells and in the desktop session alike:

- Interactive shells put `~/.cargo/bin` first on `PATH`, through `dotfiles/bash/.bashrc`, so `cargo` and `rustc` are rustup's proxies, which read the file and install a missing toolchain on first use.
- Other shells and the desktop session run mise's shims, as editors' language servers do. The `mise` role lets mise read `rust-toolchain.toml`, so the shims select the same toolchain; a missing one needs `mise install` in the project first.

`cargo install` puts programs in `~/.cargo/bin`.

## Completions

`rustup` and `cargo` have one-line loaders in `/usr/local/share/bash-completion/completions/`, such as `source <(rustup completions bash cargo 2>/dev/null)`, which bash-completion runs the first time the command is completed in a shell.

## Role Variables

- `rust_version`: the toolchain every user gets outside a project that names its own.

`user`, from the playbook, names the user the role installs it for.

## Standard Fedora

Works unchanged: it writes only under `/etc` and `/usr/local`, and into the user's home directory. Linking Rust programs needs a C compiler, `cc`, which the image provides; on standard Fedora, install `gcc`.
