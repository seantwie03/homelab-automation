# emacs

Installs Fedora's default Emacs package and Pandoc for document preview and
export, creates `~/.config/emacs`, and symlinks the tracked startup files, test
runner, and tests from `dotfiles/emacs` into that directory. Emacs-generated
package, cache, and history files stay outside the repository in the regular
`~/.config/emacs` directory.

On graphical systems, the role installs `~/.local/share/applications/emacs.desktop`, which overrides Fedora's `/usr/share/applications/emacs.desktop` for the user. It keeps the same name, so taskbar pins and file associations still use it, but it runs `emacsclient --alternate-editor= --create-frame` instead of `emacs`. Every graphical launch opens a frame on the running Emacs server, and starts the Emacs daemon if no server is running. The daemon stops when its last frame closes (`server-stop-automatically` in `dotfiles/emacs/init.el`). The bash `em` and `emg` functions follow the same model. The override replaces the whole system entry, so compare it with the system file after a major Emacs package update.

## align-tables

The role installs `/usr/local/bin/align-tables`, an Emacs Lisp script that aligns every table in the given Markdown and Org files in place, with Emacs in batch mode. The shared agent instructions in `dotfiles/agents/AGENTS.md` tell coding agents to use it. For Markdown it uses the `markdown-mode` package of the user who runs it, and installs that from NonGNU ELPA if the user does not have it.

```sh
align-tables README.md notes.org
```

It exits with status 3 and prints `FILE:LINE: table is N characters wide (limit 109)` for each aligned table wider than 109 characters. Wide tables are still aligned and saved; status 3 is only a warning that you can ignore.
