# Antigravity

Installs the Antigravity CLI, `agy`, whose `agy acp` command is the ACP server that Emacs's agent-shell uses. The role installs the latest GitHub release for every user, with `pinned_install`'s `latest_install`, so `ansible-pull` updates it. Its own updater cannot write to `/usr/local`, so it fails and changes nothing.

`agy` writes a file of its own to `~/.config/antigravity` when you sign in, so the role makes that a directory outside the repository. `agy` may ask you to sign in again after the role replaces the link that was there before.

`agy` reads its settings, such as allowed commands and trusted workspaces, from `~/.gemini/antigravity-cli/settings.json`. It also saves its own changes there, so the role does not manage that file.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role links it to `~/.gemini/GEMINI.md`. Edit the repository file directly; each new session reads the change.

The role keeps `~/.gemini` at mode `0700`, since it holds credentials.
