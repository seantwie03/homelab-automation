# Use Kiro in Emacs with agent-shell

This plan sets up Kiro as the default agent for `agent-shell` on a work machine. Other machines keep using Antigravity, the default in the shared `init.el`.

Kiro CLI includes an Agent Client Protocol (ACP) server, `kiro-cli acp`, and `agent-shell` supports it without extra packages. The settings below were tested in the Emacs test container, but no real Kiro session has been tested.

## Before you start

- Check that your company allows Kiro CLI and third-party Emacs packages, not only the Kiro IDE.
- Decide whether chats may be saved to disk. The shared `init.el` saves them as plain text in `~/.local/state/emacs/agent-shell/`, outside your projects, and they may include work code. Step 3 shows how to turn this off.
- If you sign in through AWS IAM Identity Center, ask your admin for the start URL and region.
- Commit and push the `agent-shell` changes in this repository, then pull them on the work machine.

## 1. Install Kiro CLI

Install the CLI even if you already use the Kiro IDE:

```sh
curl -fsSL https://cli.kiro.dev/install | bash
```

## 2. Sign in

Run this in a terminal and choose your organization when asked:

```sh
kiro-cli login
kiro-cli whoami
```

On a remote machine without a browser, use the device flow instead. Your organization may have it disabled.

```sh
kiro-cli login --use-device-flow
```

## 3. Make Kiro the default on this machine

Add this to `~/.config/emacs/machine-specific.el`. That file loads after the shared configuration, so its settings take priority, and it is not synced between machines.

```elisp
(setopt agent-shell-preferred-agent-config 'kiro)

;; Only if Emacs can't find kiro-cli. Use the path from `which kiro-cli'.
;; (setopt agent-shell-kiro-acp-command '("/home/YOU/.local/bin/kiro-cli" "acp"))

;; Only if chats must not be saved to disk.
;; (setopt agent-shell-transcript-file-path-function nil)
```

Restart Emacs to load it.

## 4. Check that it works

1. Open a file in a project and press `SPC a a`. A buffer whose name starts with `Kiro` should open, with the file added to the prompt.
2. Press `Esc`, then `C-o`. You should return to the line you came from.
3. Go back to the chat and send a short question. The cursor should stay in place while the response arrives.
4. Press `Esc`, then `g m`, to see which modes Kiro offers. They come from Kiro, so they may differ from Antigravity's, and there may be no Auto mode.
5. Ask for a small edit to a file tracked by git. If Kiro asks for permission, press `v` to see the diff, if it sent one. After the edit, `SPC g u` shows the unstaged changes.

The keys are listed in [editor-keybindings.org](editor-keybindings.org).

## Troubleshooting

- **Emacs can't find `kiro-cli`:** set `agent-shell-kiro-acp-command` to its full path, as shown in step 3.
- **Authentication error:** run `kiro-cli login` in a terminal, then start a new chat with `SPC a n`.
- **Other problems:** on Linux, read `$XDG_RUNTIME_DIR/kiro-log/kiro-chat.log`. On macOS, read `$TMPDIR/kiro-log/kiro-chat.log`.

## Undo

Remove the lines from `machine-specific.el` and restart Emacs. New chats use Antigravity again.

## References

- [Kiro CLI ACP documentation](https://kiro.dev/docs/cli/acp/)
- [Kiro authentication documentation](https://kiro.dev/docs/getting-started/authentication/)
- [agent-shell README](https://github.com/xenodium/agent-shell)
