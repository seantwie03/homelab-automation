---
name: test-emacs-config
description: Test this repository's Emacs configuration in an isolated Podman container instead of running host Emacs directly. Use when validating dotfiles/emacs/init.el or dotfiles/emacs/early-init.el, checking Emacs Lisp values/keybindings/package loading, or running batch Emacs commands for this config.
---

# Test Emacs Config

Use `.agents/skills/test-emacs-config/scripts/emacs-container` for Emacs
validation in this repository.

The wrapper builds a small Fedora image with `emacs-nox` using the same Fedora major version as the host from `/etc/os-release`. It mounts `dotfiles/emacs/early-init.el` and `dotfiles/emacs/init.el` into a disposable container home, mounts `dotfiles/emacs/tests` read-only at `/workspace/emacs-tests`, and keeps ELPA packages in the named Podman volume `homelab-emacs-elpa`. Pass `--agent-user` to also mount `dotfiles/emacs/agent-user.el` into the container's Emacs config directory (matching hosts with the `agent_user` role). The container drops all Linux capabilities and enables `no-new-privileges`.

Run commands through the wrapper instead of host `emacs`:

```sh
.agents/skills/test-emacs-config/scripts/emacs-container --eval '(princ "ok\n")'
```

The wrapper already loads `early-init.el` and `init.el`. Pass only additional
batch arguments such as `--eval` or `--funcall`.

The wrapper initializes package.el between `early-init.el` and `init.el`, which
matches the relevant part of normal Emacs startup and makes installed ELPA
packages available before `use-package` forms are evaluated.

Use the default cached run for normal validation:

```sh
.agents/skills/test-emacs-config/scripts/emacs-container --eval '(princ "ok\n")'
```

Use `--fresh` when changing package bootstrap behavior or when checking that a
new `use-package :ensure t` dependency can install into an empty ELPA directory:

```sh
.agents/skills/test-emacs-config/scripts/emacs-container --fresh --eval '(princ "ok\n")'
```

Use `--rebuild-image` after changing
`.agents/skills/test-emacs-config/Containerfile`.

## Stale package archives

The cached ELPA volume keeps the `archive-contents` written by its last refresh.
MELPA serves only the newest build of each package, so a cached index eventually
names tarballs that no longer exist and `use-package :ensure t` fails:

    Error (use-package): Failed to install magit: https://melpa.org/packages/with-editor-20260701.1252.tar: Not found
    Error (use-package): Cannot load magit

`package-install` does not re-read the index after a download failure. Refresh
the cached volume once, then rerun the original command:

```sh
.agents/skills/test-emacs-config/scripts/emacs-container --eval '(package-refresh-contents)'
```

Prefer this over `--fresh`, which discards the volume and reinstalls every
package. Treat a package that fails to install as an invalid run rather than a
failure of the change under test: its `use-package` block never executed, so the
commands, variables, and bindings it provides are absent.

## Custom function tests

`mise run emacs:test` runs both commands below. `mise.toml` has the details, and the repository's other checks.

Run the ERT tests for custom functions defined in `dotfiles/emacs/init.el` (simulating a host without `agent_user`):

```sh
.agents/skills/test-emacs-config/scripts/emacs-container \
    --load /workspace/emacs-tests/init-test.el \
    --funcall ert-run-tests-batch-and-exit
```

To also test `dotfiles/emacs/agent-user.el` (simulating a workstation with the `agent_user` role):

```sh
.agents/skills/test-emacs-config/scripts/emacs-container --agent-user \
    --load /workspace/emacs-tests/init-test.el \
    --load /workspace/emacs-tests/agent-user-test.el \
    --funcall ert-run-tests-batch-and-exit
```

These tests call the functions directly. Keep keymap assertions in
focused tests only when a binding requires behavior beyond loading the
configuration successfully.

## Keybinding validation

When changing a keybinding, update `docs/editor-keybindings.org` and run the
configuration smoke test:

```sh
.agents/skills/test-emacs-config/scripts/emacs-container \
    --eval '(princ "ok\n")'
```

There is no maintained assertion file that duplicates every documented
keybinding. Inspect a focused binding with `key-binding`, `keymap-lookup`, or
the relevant Evil API when a change needs more direct verification.

Use this for:

- verifying the config loads
- checking variable values and key bindings
- confirming packages installed by `use-package :ensure t` are available
- avoiding writes to `dotfiles/emacs/`

Do not use the wrapper to save edits to the config files. Edit tracked files in
the repository normally, then validate with the container.
