# Claude Code

Installs Claude Code and `claude-agent-acp`, the ACP server that Emacs's agent-shell uses for it. The role installs the latest GitHub release for every user, with `pinned_install`'s `latest_install`, so `ansible-pull` updates it. The adapter is a standalone build with its own copy of Claude Code, so it needs no Node.js.

`/etc/claude-code/managed-settings.json` sets `DISABLE_UPDATES`, which also turns off `claude update`. Without it, Claude Code would install its updates as a second copy in `~/.local/bin`, which comes before `/usr/local/bin` on `PATH`.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role links it to `~/.claude/CLAUDE.md`. Edit the repository file directly; each new session reads the change.

The role keeps `~/.claude` at mode `0700`, since it holds credentials.
