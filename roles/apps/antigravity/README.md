# Antigravity

Installs the Antigravity CLI, `agy`, whose `agy acp` command is the ACP server that Emacs's agent-shell uses. The role installs the latest GitHub release for every user, with `pinned_install`'s `latest_install`, so `ansible-pull` updates it. Its own updater cannot write to `/usr/local`, so it fails and changes nothing.

`agy` writes a file of its own to `~/.config/antigravity` when the user signs in. The role keeps that a normal directory: it used to be a link into this repository, which put the file in a public place. After the role replaces the link, `agy` may ask the user to sign in again.

`agy` reads its settings, including the commands it may run without asking, from `~/.gemini/antigravity-cli/settings.json`. It also writes to that file, so the role does not manage it.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role links it to `~/.gemini/GEMINI.md`. Edit the repository file directly; each new session reads the change.

The role keeps `~/.gemini` at mode `0700`, since it holds credentials.
