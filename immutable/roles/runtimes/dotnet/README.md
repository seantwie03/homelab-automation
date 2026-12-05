# .NET

Pins the .NET SDK for every user in `/etc/mise/conf.d/dotnet.toml`, and installs it with mise into the home directory of the user named in the `user` variable. The role depends on the `mise` role, which installs mise and puts each user's shims on `PATH`. mise runs Microsoft's `dotnet-install` script, and every SDK of a user installs into one directory, `~/.local/share/mise/dotnet-root`, so a project's `global.json` can select any SDK installed there. Neovim's Mason uses it for the Roslyn language server.

`dotnet` itself runs through its shim. App hosts, the native launchers of built .NET programs such as Mason's Roslyn language server, find the runtime through `DOTNET_ROOT` instead, which the role sets to that directory for every user: in login shells through `/etc/profile.d/dotnet.sh`, and in the desktop session through `/usr/local/lib/environment.d/60-dotnet.conf`. Without it, an app host fails with "You must install .NET to run this application."

## Completions

`dotnet` has a one-line loader in `/usr/local/share/bash-completion/completions/`, `source <(dotnet completions script bash 2>/dev/null)`, which bash-completion runs the first time the command is completed in a shell.

## Role Variables

- `dotnet_sdk_version`: the SDK every user gets.

`user`, from the playbook, names the user the role installs it for.

## Standard Fedora

Works unchanged: it writes only under `/etc` and `/usr/local`, and into the user's home directory. The SDK needs `libicu`, which Fedora installs by default.
