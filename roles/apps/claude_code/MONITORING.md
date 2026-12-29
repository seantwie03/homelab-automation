# claude_code Role - Monitoring

```sh
type -a claude claude-agent-acp
claude --version
claude-agent-acp --version
claude doctor | grep Auto-updates
```

Expected: both commands only in `/usr/local/bin`, with no copy in `~/.local/bin`, and the latest release as of the last `ansible-pull` run. Auto-updates are disabled by `DISABLE_UPDATES`.
