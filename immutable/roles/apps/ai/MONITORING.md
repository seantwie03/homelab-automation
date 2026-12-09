# ai Role - Monitoring

Run as the user:

```sh
for c in claude codex opencode agy; do printf '%s: ' "$c"; "$c" --version 2>&1 | head -1; done
readlink ~/.local/bin/opencode ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/GEMINI.md
grep -l -E 'Codex installer|\.opencode' ~/.bashrc ~/.bash_profile ~/.profile 2>/dev/null
```

Expected: each agent prints a version released in the last few days, since each updates itself. An older one means its updater is failing: run `claude update`, `codex update`, `opencode upgrade`, or `agy update` and read its error. The links point at `~/.opencode/bin/opencode` and the repository's `dotfiles/agents/AGENTS.md`. The `grep` prints nothing: no installer added itself to the bash dotfiles.
