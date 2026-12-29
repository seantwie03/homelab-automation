# Antigravity

Installs the Antigravity CLI, `agy`, whose `agy acp` command is the ACP server that Emacs's agent-shell uses. The role installs the latest GitHub release for every user, with `pinned_install`'s `latest_install`, so `ansible-pull` updates it. Its own updater cannot write to `/usr/local`, so it fails and changes nothing.

The role links `dotfiles/antigravity` to `~/.config/antigravity`, which allows safe read-only Linux and Git commands in every project.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role links it to `~/.gemini/GEMINI.md`. Edit the repository file directly; each new session reads the change.

The role keeps `~/.gemini` at mode `0700`, since it holds credentials.
