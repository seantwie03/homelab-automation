# Multi-Root Projects Across Emacs and Kiro

This guide documents a machine-local setup for pairing unrelated plain note directories—such as individual feature folders under `~/u/features/` and shared domain research folders under `~/u/research/`—so that Emacs (`project.el`, `tabspaces`, `consult`, `agent-shell`) and Kiro CLI v3 (both via ACP and standalone) treat each pair as a single workspace.

## Scenario and Design

Suppose you have shared research folders (for example, `~/u/research/instructor` and `~/u/research/bid-award`) and many feature folders with unrelated names (for example, `~/u/features/CT-1001`). Opening `~/u/features/CT-1001` in Emacs should make file finding (`SPC .`), project text search (`SPC s t`, `SPC s s`), `agent-shell` `@` file completion, and Kiro ACP sessions work across both `~/u/features/CT-1001` and `~/u/research/instructor`—without symlinks, without switching away from built-in `project.el`, and without losing context when jumping into a file inside the shared research folder.

Because this workflow is work-specific, all Emacs configuration belongs in `~/.config/emacs/machine-specific.el` (which `dotfiles/emacs/init.el` loads last).

## The `.project` Manifest Format

`init.el` already configures `project-vc-extra-root-markers` to recognize `.project` in non-Git directories. Rather than keeping `.project` empty, list one extra directory per line inside a feature folder's `.project` file:

```text
# ~/u/features/CT-1001/.project
../../research/instructor
```

- Blank lines and lines starting with `#` are ignored.
- Paths may be relative to the directory containing `.project`, absolute, or start with `~/`.
- Empty `.project` files continue to behave as normal single-root projects.

## Emacs Setup (`~/.config/emacs/machine-specific.el`)

Paste the following block into `~/.config/emacs/machine-specific.el`:

```elisp
;;; Multi-root `.project' manifests + Kiro ACP additionalDirectories

(defun my--project-file-external-roots (root)
  "Return existing directory paths listed in ROOT/.project."
  (let ((file (expand-file-name ".project" root)))
    (when (file-readable-p file)
      (with-temp-buffer
        (insert-file-contents file)
        (let (dirs)
          (dolist (line (split-string (buffer-string) "\n" t "[[:space:]]+"))
            (unless (string-prefix-p "#" line)
              (let ((dir (file-name-as-directory (expand-file-name line root))))
                (when (file-directory-p dir)
                  (push dir dirs)))))
          (nreverse dirs))))))

(defun my/project-try-linked (dir)
  "Recognize a directory containing a non-empty `.project' manifest."
  (when-let* ((root (locate-dominating-file dir ".project"))
              (root (file-name-as-directory (expand-file-name root)))
              ((my--project-file-external-roots root)))
    (cons 'my-linked root)))

(defun my/project-try-tab-external (dir)
  "Keep DIR in the current tab's project when DIR is one of its external roots."
  (when (and (bound-and-true-p tabspaces-mode)
             (not (bound-and-true-p tabspaces--resolving-tab-project)))
    (let* ((tabspaces--resolving-tab-project t)
           (tab-name (alist-get 'name (tab-bar--current-tab)))
           (tab-root (and tab-name (tabspaces--get-project-for-tab tab-name)))
           (tab-proj (and tab-root (project-current nil tab-root))))
      (when (and tab-proj
                 (seq-some (lambda (ext) (file-in-directory-p dir ext))
                           (project-external-roots tab-proj)))
        tab-proj))))

(with-eval-after-load 'project
  (cl-defmethod project-root ((project (head my-linked)))
    (cdr project))

  (cl-defmethod project-external-roots ((project (head my-linked)))
    (my--project-file-external-roots (cdr project)))

  ;; Tab check runs first so jumping into a linked directory (even if it has
  ;; its own `.project') stays anchored to the current feature tab.
  (add-hook 'project-find-functions #'my/project-try-tab-external -20)
  (add-hook 'project-find-functions #'my/project-try-linked -10))

(defun my/project-add-external-root (dir)
  "Append DIR to the current project's `.project' manifest."
  (interactive
   (list (read-directory-name "Add external root: "
                              (if (file-directory-p "~/u/research/")
                                  "~/u/research/"
                                default-directory)
                              nil t)))
  (let* ((pr (project-current))
         (root (if pr (project-root pr) default-directory))
         (manifest (expand-file-name ".project" root))
         (target (directory-file-name (expand-file-name dir)))
         (entry (file-relative-name target root))
         (existing (mapcar #'directory-file-name
                           (my--project-file-external-roots root))))
    (if (member target existing)
        (message "Already linked in %s: %s" manifest entry)
      (with-temp-buffer
        (when (file-exists-p manifest)
          (insert-file-contents manifest)
          (goto-char (point-max))
          (unless (or (bobp) (bolp))
            (insert "\n")))
        (insert entry "\n")
        (write-region (point-min) (point-max) manifest))
      (message "Linked %s in %s" entry manifest))))

;; SPC . / SPC s t / SPC s s across project root + external roots
(defun my/project-search-directories ()
  "Return the current project root plus any external roots, or nil."
  (when-let* ((pr (project-current))
              (externals (project-external-roots pr)))
    (cons (project-root pr) externals)))

(defun my/consult-ripgrep (&optional dir initial)
  "Run `consult-ripgrep' across the project and any external roots."
  (interactive "P")
  (consult-ripgrep (or dir (my/project-search-directories)) initial))

(defun my/search-project-symbol-at-point ()
  "Search the current project and any external roots for the symbol at point."
  (interactive)
  (consult-ripgrep (my/project-search-directories) (thing-at-point 'symbol t)))

(keymap-set my/leader-map "." #'project-or-external-find-file)
(keymap-set my/leader-search-map "t" #'my/consult-ripgrep)

;; Kiro ACP v3 `additionalDirectories' + `@' file completion in agent-shell
(defun my/agent-shell-add-additional-directories (args)
  "Inject `additionalDirectories' into Kiro ACP session requests."
  (when-let* ((state (map-elt args :state))
              ((eq (map-nested-elt state '(:agent-config :identifier)) 'kiro))
              (request (map-elt args :acp-request))
              ((member (map-elt request :method)
                       '("session/new" "session/load"
                         "session/resume" "session/fork")))
              (params (map-elt request :params))
              (cwd (map-elt params 'cwd))
              (proj (project-current nil (file-name-as-directory cwd)))
              (externals (project-external-roots proj)))
    (let ((dirs (vconcat (mapcar (lambda (d)
                                   (directory-file-name (expand-file-name d)))
                                 externals))))
      (append (assq-delete-all :params (copy-alist request))
              (list (cons :params
                          (append params `((additionalDirectories . ,dirs)))))))))

(with-eval-after-load 'agent-shell
  (add-hook 'agent-shell-outgoing-request-decorator-functions
            #'my/agent-shell-add-additional-directories))

(with-eval-after-load 'agent-shell-project
  (defun my/agent-shell-project-files (orig-fn)
    "Include `project-external-roots' in `agent-shell' @ file completion."
    (if-let* ((proj (project-current))
              (externals (project-external-roots proj))
              (root (file-name-as-directory (expand-file-name (project-root proj)))))
        (mapcar (lambda (f)
                  (if (string-prefix-p root f)
                      (string-remove-prefix root f)
                    (file-relative-name f root)))
                (project-files proj (cons root externals)))
      (funcall orig-fn)))

  (advice-add #'agent-shell--project-files :around #'my/agent-shell-project-files))
```

### How Each Piece Works

- **`my/project-try-linked` and `project-external-roots`**: Reads `.project` on demand so edits take effect immediately without restarting Emacs.
- **`my/project-try-tab-external`**: Keeps `project-current` anchored to the active `tabspaces` feature tab after you jump into a file under `~/u/research/instructor`, even if that research folder also has its own `.project` file for standalone use. Opening the same research file in two different feature tabs resolves to each tab's respective feature project.
- **`SPC .` (`project-or-external-find-file`)**: Built into `project.el`. Uses `project--read-file-cpd-relative` by default, so candidates display cleanly relative to their common parent (`features/CT-1001/...` and `research/instructor/...`).
- **`SPC s t` and `SPC s s`**: Passes `(cons root externals)` directly to `consult-ripgrep`, which natively accepts a list of directories. Prefixing with `C-u` still prompts for custom directories.
- **`my/project-add-external-root`**: Interactive helper (`M-x my/project-add-external-root`) to link a research directory into the current folder's `.project` file as a relative path without creating duplicates.
- **Kiro ACP v3 (`my/agent-shell-add-additional-directories`)**: Uses `agent-shell`'s public `agent-shell-outgoing-request-decorator-functions` hook to append `additionalDirectories` on `session/new`, `session/load`, `session/resume`, and `session/fork` when the active agent is Kiro. Returning `nil` for other methods or agents leaves those requests unchanged.
- **`agent-shell` `@` completion (`my/agent-shell-project-files`)**: Includes external-root files in `@` completion so you can mention research files directly in prompts, and `SPC a q` / `SPC a s` / `SPC a f` from research buffers route to the current tab's Kiro shell.

## Standalone `kiro-cli` Support

When running `kiro-cli` directly in a terminal outside Emacs, Kiro does not receive `additionalDirectories` from `agent-shell`. Use a global Kiro CLI v3 `SessionStart` hook so Kiro gets the linked directories immediately on turn 0 with zero token overhead in repositories that have no `.project` file.

Create `~/.kiro/hooks/project-links.json`:

```json
{
  "version": "v1",
  "hooks": [
    {
      "name": "load-project-external-roots",
      "trigger": "SessionStart",
      "action": {
        "type": "command",
        "command": "~/.kiro/hooks/project-links.sh"
      }
    }
  ]
}
```

Create `~/.kiro/hooks/project-links.sh` and mark it executable (`chmod +x ~/.kiro/hooks/project-links.sh`):

```sh
#!/bin/sh
[ -r .project ] || exit 0

dirs=""
while IFS= read -r line || [ -n "$line" ]; do
    line=$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
    case "$line" in
        ""|\#*) continue ;;
        "~/"*) path="$HOME/${line#\~/}" ;;
        /*) path="$line" ;;
        *) path="$PWD/$line" ;;
    esac
    if [ -d "$path" ]; then
        resolved=$(cd "$path" && pwd -P)
        dirs="${dirs}${dirs:+
}- $resolved"
    fi
done < .project

if [ -n "$dirs" ]; then
    printf 'Additional workspace directories for this task (from .project):\n%s\nTreat these alongside the working directory when searching or reading context.\n' "$dirs"
fi
```

Also allow `~/u/research/**` in your global Kiro `permissions.yaml` (`fs_read`, plus `fs_write` if you want Kiro to update research notes). This avoids permission prompts in standalone `kiro-cli` and also covers Kiro sub-agents, which run with isolated permission state rather than inheriting ad-hoc approvals from the parent turn.

If you prefer not to use hooks, a minimal global steering file in `~/.kiro/steering/project-links.md` instructing Kiro to check for `.project` in the working directory and treat any listed paths as additional workspace directories is a simpler fallback (at the cost of a small global prompt footprint and a file read when needed).

## Smoke-Test Checklist

1. Open a feature folder such as `~/u/features/CT-1001/` in a Tabspaces tab (`SPC TAB p`), run `M-x my/project-add-external-root`, and select `~/u/research/instructor`.
2. Press `SPC .` and verify candidates appear from both `features/CT-1001/...` and `research/instructor/...`.
3. Press `SPC s t` and verify ripgrep matches text across both directories.
4. Open a file inside `~/u/research/instructor/`, then press `SPC .` and `SPC s t` again to verify they remain anchored to `CT-1001` plus `instructor`.
5. Run `M-x agent-shell-toggle-logging`, start Kiro with `SPC a a`, and inspect the `*acp traffic*` buffer to verify `session/new` contains `"additionalDirectories": ["/Users/.../u/research/instructor"]` and succeeds without schema errors.
6. Type `@` in the Kiro `agent-shell` buffer and verify files from both directories appear in completion.
7. Run standalone `kiro-cli` inside `~/u/features/CT-1001/` and verify it knows about `~/u/research/instructor` without being told manually.
