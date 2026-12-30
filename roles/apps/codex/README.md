# Codex

Installs Codex with its bash completion, and configures it for the user in `user`. The role installs the latest GitHub release for every user, with `pinned_install`'s `latest_install`, so `ansible-pull` updates it. `codex update` does not work with this install.

The role has two entry points:

- `main`: installs Codex, and sets up the shared instructions and the OpenRouter profile for `user`.
- `install`: only installs Codex. Include it with `tasks_from: install` when another role needs the command.

## Shared Agent Instructions

`dotfiles/agents/AGENTS.md` holds user-level instructions that apply to every project. The role links it to `~/.codex/AGENTS.md`. Edit the repository file directly; each new session reads the change.

## Command Rules

The role links `dotfiles/codex/rules/user.rules` to `~/.codex/rules/user.rules`, which stops Codex from using `sudo`, `pkexec`, or `run0` in any project. It applies only to `user`. The rules in this repository's `.codex/rules/` apply to every user who trusts the repository, including `ai-health-monitor`, which needs some `sudo` commands. Codex saves the commands that the user approves in `default.rules`, next to the link.

## OpenRouter Profile

The regular `codex` command keeps the ChatGPT sign-in. `~/bin/codex-openrouter` runs `codex --profile openrouter`, whose profile the role links from `dotfiles/codex/openrouter.config.toml`. Edit that file to change the model or reasoning effort.

After the role has run, create the API key file by hand:

```sh
echo -n 'sk-or-...' > ~/.config/openrouter/openrouter-api-key
chmod 0400 ~/.config/openrouter/openrouter-api-key
```
