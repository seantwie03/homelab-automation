# Rust

Installs Rust from Fedora's repositories, so `dnf` keeps every user on Fedora's current stable version:

- `cargo`, which brings in the compiler, `rustc`
- `clippy`, for `cargo clippy`
- `rustfmt`, for `cargo fmt` and for formatting through `rust-analyzer`
- `rust-src`, the standard library's source, which `rust-analyzer` reads
- `gcc`, which Rust uses to link programs

Emacs and Neovim run `rust-analyzer` from Mason, which this role does not install. `cargo install` puts programs in `~/.cargo/bin`.

## Projects that need another toolchain

Fedora's `cargo` ignores a project's `rust-toolchain.toml`. A project that needs the version it names, or a nightly toolchain, may fail to build. If such projects become common, install Rust with mise instead, which installs `rustup` and lets each project choose its toolchain.
