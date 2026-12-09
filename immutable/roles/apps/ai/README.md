# AI

Installs coding agents for the user in `user`, Claude Code, Codex, OpenCode, and the Antigravity CLI, and links their shared instructions and settings from the repository's dotfiles.

## Installing the agents

Each agent releases about daily and updates itself, so the role runs its vendor's installer once, as the user from the home directory, and leaves updates to the agent. Each task runs only when the agent's command is missing, so the role pins no versions.

- Claude Code: `https://claude.ai/install.sh` installs `~/.local/bin/claude`, which updates itself in the background; `claude update` updates it at once.
- Codex: `https://chatgpt.com/codex/install.sh` installs `~/.local/bin/codex`; `codex update` updates it.
- OpenCode 2: `https://opencode.ai/v2/install` installs `~/.opencode/bin/opencode`, which the role links as `~/.local/bin/opencode`; `opencode upgrade` updates it.
- Antigravity CLI: `https://antigravity.google/cli/install.sh` installs `~/.local/bin/agy`, which updates itself in the background; `agy update` updates it at once.

`vars/main.yml` lists the installers in `ai_installers`.

- Claude Code's, Codex's, and the Antigravity CLI's installers check each download against their vendor's published checksums. OpenCode's downloads its npm package from npm's registry and checks nothing more.
- Some installers add their directory to a shell startup file when it is not on `PATH`, and the user's startup files are the repository's bash dotfiles. The role runs every installer with `~/.local/bin` on `PATH`, as the user's shells and session have it from the `cli` role, so Codex's leaves them alone, and passes OpenCode's `--no-modify-path`. OpenCode always installs to `~/.opencode/bin`, so the role links `~/.local/bin/opencode` to it.
- mise is not an alternative here. An agent installed by mise cannot update itself: `codex update` and `opencode upgrade` report that they cannot detect the installation method, and mise would still list the version it installed. Pinning versions in mise instead would mean a version bump every day or so.

The role also creates the directories the agents and their settings use in the home directory, with mode `0700`, since several hold credentials.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role symlinks it to the global instruction file of each agent:

| Agent       | Global instruction file |
|-------------|-------------------------|
| Claude Code | `~/.claude/CLAUDE.md`   |
| Codex       | `~/.codex/AGENTS.md`    |
| Antigravity | `~/.gemini/GEMINI.md`   |

Edit the repository file directly; each agent reads the change in its next session.

The instructions tell agents to align Markdown and Org tables with `align-tables`, an Emacs Lisp script that the role installs to `~/bin/align-tables`. It aligns every table in the given files in place with Emacs in batch mode, so Emacs and the `markdown-mode` package from the Emacs configuration must be installed:

```sh
align-tables README.md notes.org
```

It exits with status 3 and prints `FILE:LINE: table is N characters wide (limit 109)` for each aligned table wider than 109 characters. Wide tables are still aligned and saved; status 3 is only a warning that you can ignore.

## Antigravity Settings

The role symlinks the `dotfiles/antigravity` directory in this repository to `~/.config/antigravity`. This provides user-level permission allowlists for safe read-only Linux and Git commands across all projects.

## Codex OpenRouter Profile

The regular `codex` command is left unchanged so it can continue using the ChatGPT/free-tier authentication path.

The role symlinks `dotfiles/codex/openrouter.config.toml` in this repository to `~/.codex/openrouter.config.toml`. Edit it directly to change the model or reasoning effort; changes take effect on the next `codex` run.

A convenience wrapper is also installed, `~/bin/codex-openrouter`, which runs:

```sh
codex --profile openrouter
```

After the role has run, create the OpenRouter API key file manually:

```sh
echo -n 'sk-or-...' > ~/.config/openrouter-api-key
chmod 0400 ~/.config/openrouter-api-key
```

The profile reads the API key from `~/.config/openrouter-api-key` through Codex command-backed provider authentication. The key is not stored in this repository.

## Standard Fedora

The role works unchanged on a standard Fedora install: it writes only in the user's home directory. The installers need `curl`, `tar`, `jq`, and `zstd`.
