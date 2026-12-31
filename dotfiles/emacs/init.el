;;; init.el --- Init file -*- lexical-binding: t -*-

;;; Guardrail
(when (< emacs-major-version 30)
  (error "This configuration only works with Emacs 30 and newer; you have version %s" emacs-major-version))

(use-package auto-dark
  :ensure t
  :custom
  (auto-dark-themes '((modus-vivendi) (modus-operandi)))
  :config
  (auto-dark-mode 1)
  ;; The initial frame of a non-daemon startup begins invisible (see
  ;; early-init.el) so it never paints before the theme above is active.
  ;; Reveal it now that the theme is set, rather than waiting for the rest
  ;; of init.el to finish loading.
  (unless (daemonp)
    (make-frame-visible)))

;;; Generated state
(require 'xdg)

(defvar my--state-directory (expand-file-name "emacs/" (xdg-state-home))
  "Directory for backups, auto-saves, and tabspaces sessions.")

(use-package cus-edit
  :ensure nil
  :custom
  (custom-file (expand-file-name "custom.el" user-emacs-directory))
  :config
  (load custom-file 'noerror 'nomessage))

(use-package files
  :ensure nil
  :init
  ;; Keep generated backup and auto-save files out of project directories.
  (dolist (dir (list
                (expand-file-name "backups/" my--state-directory)
                (expand-file-name "auto-saves/" my--state-directory)))
    (make-directory dir t))

  :custom
  (backup-directory-alist `(("." . ,(expand-file-name "backups/" my--state-directory))))
  (auto-save-file-name-transforms
   `((".*" ,(expand-file-name "auto-saves/" my--state-directory) t)))
  (create-lockfiles nil))

(use-package buffer-guardian
  :ensure t
  :custom
  (buffer-guardian-save-on-buffer-switch t)
  (buffer-guardian-save-on-window-selection-change t)
  (buffer-guardian-save-on-frame-closure t)
  (buffer-guardian-save-on-focus-loss nil)
  (buffer-guardian-save-on-minibuffer-setup nil)
  (buffer-guardian-save-on-window-configuration-change nil)
  (buffer-guardian-save-all-buffers-idle nil)
  (buffer-guardian-save-all-buffers-interval nil)
  :config
  (buffer-guardian-mode 1))

(savehist-mode 1)
(save-place-mode 1)

(use-package recentf
  :ensure nil
  :custom
  (recentf-max-saved-items 200)
  (recentf-auto-cleanup 'never)
  :config
  (recentf-mode 1))

;;; UI
(use-package faces
  :ensure nil
  :config
  (defun my/apply-default-font ()
    "Set the default face to the first installed font from a preference list.
Uses `font-family-list' rather than `fac-efont-family-alternatives' because
the Windows (GDI) font backend silently substitutes a missing family instead
of reporting it absent, which defeats the alternatives fallback."
    (when (display-graphic-p)
      (when-let* ((font (seq-find (lambda (f) (member f (font-family-list)))
                                  '("Iosevka Curly"
                                    "Iosevka SS12")))) ;; Ubuntu Mono
        (set-face-attribute 'default nil :family font :height 140))))
  (if (daemonp)
      (add-hook 'server-after-make-frame-hook #'my/apply-default-font)
    (my/apply-default-font)))

(use-package startup
  :ensure nil
  :no-require t
  :preface
  (defun my/initial-buffer ()
    "Return the default Org notes buffer when `org-directory' exists.
Fall back to `*scratch*' so startup does not seed buffers with a
missing `default-directory'."
    ;; org is deferred, so load it here to bind org-directory and
    ;; org-default-notes-file.
    (require 'org)
    (if (file-directory-p org-directory)
        (find-file org-default-notes-file)
      (get-buffer-create "*scratch*")))
  :custom
  (inhibit-splash-screen t)
  (initial-major-mode 'org-mode)
  (initial-buffer-choice #'my/initial-buffer))

(use-package modus-themes
  :ensure nil
  :no-require t
  :custom
  (modus-themes-headings
   '((1 . (1.25))
     (2 . (1.20))
     (3 . (1.15))
     (4 . (1.10))
     (5 . (1.05))
     (6 . (1.0))))
  (modus-operandi-palette-overrides
   '((bg-mode-line-active fringe)))
  (modus-vivendi-palette-overrides
   '((bg-mode-line-active fringe))))

(setopt use-short-answers t)
(setopt ring-bell-function #'ignore)
(setq-default line-spacing 0.1)
(use-package paren
  :ensure nil
  :config
  (show-paren-mode 1)
  (setq show-paren-context-when-offscreen 'overlay))
(blink-cursor-mode -1)
(global-visual-line-mode 1)

;; Scroll like Vim's scrolloff: keep point away from the window edges.
(setopt scroll-margin 8)
(setopt scroll-conservatively 101)
(setopt scroll-step 1)
(setopt scroll-preserve-screen-position t)
(setq next-screen-context-lines 8)

(use-package term/xterm
  :ensure nil
  :custom
  (xterm-extra-capabilities '(setSelection))
  :config
  ;; The initial terminal frame is initialized before init.el is loaded.
  (unless (or (daemonp) (display-graphic-p))
    (xterm--init-activate-set-selection)))

(use-package term/ns-win
  :ensure nil
  :defer t
  :config
  ;; macOS GUI Emacs overrides global Home/End to jump to buffer boundaries;
  ;; restore line-based movement to match Linux and Windows.
  (keymap-global-set "<home>" #'move-beginning-of-line)
  (keymap-global-set "<end>" #'move-end-of-line)
  (keymap-global-set "<kp-home>" #'move-beginning-of-line)
  (keymap-global-set "<kp-end>" #'move-end-of-line))

;;; Terminal Emacs Support
;; Kitty Keyboard Protocol: lets the terminal transmit the modified named-key chords
(use-package kkp
  :ensure t
  :preface
  (defun my/kkp-translate-c-i (keys)
    "Decode KKP `C-i' as `C-<i>' so it stays distinct from `TAB'."
    (if (equal keys "\t")
        (kbd "C-<i>")
      keys))
  :hook (tty-setup . global-kkp-mode)
  :config
  (advice-add #'kkp--translate-terminal-input
              :filter-return #'my/kkp-translate-c-i))

;; Mouse: send clicks, drags, and wheel events from the terminal to Emacs
(xterm-mouse-mode 1)

;;; Terminal Clipboard Paste
(use-package select
  :ensure nil
  :preface
  (defun my/tty-clipboard-paste ()
    "Return the OS clipboard contents as a string or nil."
    (when-let* ((cmd (cond
                      ((eq system-type 'darwin) '("pbpaste"))
                      ((eq system-type 'windows-nt)
                       '("powershell.exe" "-NoProfile" "-Command" "Get-Clipboard"))
                      ((and (getenv "WAYLAND_DISPLAY") (executable-find "wl-paste"))
                       '("wl-paste" "--no-newline"))
                      ((executable-find "powershell.exe") ; WSL fallback
                       '("powershell.exe" "-NoProfile" "-Command" "Get-Clipboard")))))
      (with-temp-buffer
        (when (zerop (apply #'call-process (car cmd) nil t nil (cdr cmd)))
          (let ((text (replace-regexp-in-string "\r\n" "\n" (buffer-string))))
            ;; PowerShell's Get-Clipboard appends a trailing newline.
            (when (string-match-p "powershell\\.exe\\'" (car cmd))
              (setq text (replace-regexp-in-string "\n\\'" "" text)))
            text)))))
  (defun my/tty-interprogram-paste ()
    "Return new OS clipboard text for a tty frame, or nil.
Like `gui-selection-value', ignore clipboard text that matches the
newest kill, so `current-kill' returns the kill with its text
properties, such as the handler that makes an Evil `yy' paste linewise.
Like Neovim, mark other clipboard text that ends in a newline linewise."
    (let ((text (my/tty-clipboard-paste)))
      (cond
       ((or (null text)
            (and kill-ring
                 (string= text (substring-no-properties (car kill-ring)))))
        nil)
       ((and (string-suffix-p "\n" text)
             (fboundp 'evil-yank-line-handler))
        (propertize text 'yank-handler '(evil-yank-line-handler nil t)))
       (t text))))
  (defun my/interprogram-paste ()
    "Paste the window-system selection in GUI frames, the OS clipboard in tty."
    (if (display-graphic-p)
        (gui-selection-value)
      (my/tty-interprogram-paste)))

  :custom
  (kill-do-not-save-duplicates t)
  (save-interprogram-paste-before-kill 100000)

  :config
  (setq interprogram-paste-function #'my/interprogram-paste))

(use-package display-line-numbers
  :ensure nil
  :preface
  (defun my/disable-line-numbers ()
    "Disable line numbers in the current buffer."
    (display-line-numbers-mode -1))
  :hook
  ((org-mode markdown-mode ghostel-mode) . my/disable-line-numbers)
  :custom
  (display-line-numbers-width-start t)
  (display-line-numbers-grow-only t)
  :config
  (global-display-line-numbers-mode 1))

(use-package doom-modeline
  :ensure t
  :custom
  (doom-modeline-bar-width 1)
  (doom-modeline-icon t)
  (doom-modeline-battery nil)
  (doom-modeline-time nil)
  :config
  (column-number-mode 1)
  (line-number-mode 1)
  (doom-modeline-mode 1)
  (set-face-attribute 'mode-line nil :height 130)
  (doom-modeline-remove-segment 'misc-info 'main)
  (doom-modeline-add-segment 'misc-info 'buffer-position :after 'main)
  (doom-modeline-refresh-bars))

;;; Editing
;; Use spaces by default; EditorConfig can override this per project.
(setq-default indent-tabs-mode nil)
(setq-default tab-width 4)
(setq-default show-trailing-whitespace t)
(setopt sentence-end-double-space nil)
(prefer-coding-system 'utf-8)
(editorconfig-mode 1)
(delete-selection-mode 1)

(use-package evil
  :ensure t
  :preface
  ;; Binding helper
  (defun my/keymap-set-many (keymaps key command)
    "Bind KEY to COMMAND in each keymap in KEYMAPS."
    (dolist (keymap keymaps)
      (keymap-set keymap key command)))

  ;; Editing commands
  (defun my/evil-normal-state-and-save ()
    "Enter Evil normal state and save the current buffer."
    (interactive)
    (evil-normal-state)
    (save-buffer))

  (defun my/evil-open-line-above-and-stay-normal (count)
    "Open COUNT lines above point and return to Evil normal state."
    (interactive "p")
    (evil-open-above count)
    (evil-normal-state))

  (defun my/evil-open-line-below-and-stay-normal (count)
    "Open COUNT lines below point and return to Evil normal state."
    (interactive "p")
    (evil-open-below count)
    (evil-normal-state))

  ;; Motion commands
  (defun my/evil-smart-beginning-of-line ()
    "Toggle between indentation and the beginning of the current line."
    (interactive)
    (let ((first-nonblank-position
           (save-excursion
             (evil-first-non-blank)
             (point))))
      (if (= (point) first-nonblank-position)
          (evil-beginning-of-line)
        (evil-first-non-blank))))

  (defun my/evil-command-and-recenter (command)
    "Call COMMAND interactively, then center point in the window."
    (call-interactively command)
    (recenter))

  (defun my/evil-scroll-down-and-center ()
    "Scroll down half a page and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-scroll-down))

  (defun my/evil-scroll-up-and-center ()
    "Scroll up half a page and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-scroll-up))

  (defun my/evil-search-next-and-center ()
    "Repeat the last search and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-search-next))

  (defun my/evil-search-previous-and-center ()
    "Repeat the last search backward and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-search-previous))

  (defun my/evil-backward-paragraph-and-center ()
    "Move backward by a paragraph and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-backward-paragraph))

  (defun my/evil-forward-paragraph-and-center ()
    "Move forward by a paragraph and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'evil-forward-paragraph))

  ;; Yank highlight, like Neovim's `vim.hl.on_yank'
  (defvar my--evil-yank-highlight-overlays nil
    "Overlays that highlight the text of the most recent Evil yank.")

  (defvar my--evil-yank-highlight-timer nil
    "Timer that clears the Evil yank highlight.")

  (defun my/evil-yank-highlight-clear ()
    "Remove the Evil yank highlight and cancel its pending clear."
    (when my--evil-yank-highlight-timer
      (cancel-timer my--evil-yank-highlight-timer)
      (setq my--evil-yank-highlight-timer nil))
    (mapc #'delete-overlay my--evil-yank-highlight-overlays)
    (setq my--evil-yank-highlight-overlays nil)
    (remove-hook 'pre-command-hook #'my/evil-yank-highlight-clear))

  (defun my/evil-yank-highlight (beg end &optional type &rest _)
    "Briefly highlight the text from BEG to END that an Evil yank copied.
Highlight each row separately when TYPE is `block'.  Clear the highlight
after 150 ms, like Neovim, or at the next command.  Deletes and changes
also call `evil-yank', so only highlight when the command is a yank.
Intended as `:after' advice for `evil-yank'."
    (when (memq this-command '(evil-yank evil-yank-line))
      (my/evil-yank-highlight-clear)
      (let ((add-overlay
             (lambda (row-beg row-end)
               (let ((overlay (make-overlay row-beg row-end)))
                 (overlay-put overlay 'face 'isearch)
                 (overlay-put overlay 'priority 1000)
                 (push overlay my--evil-yank-highlight-overlays)))))
        (if (eq type 'block)
            (evil-apply-on-block add-overlay beg end nil)
          (funcall add-overlay beg end)))
      (setq my--evil-yank-highlight-timer
            (run-with-timer 0.15 nil #'my/evil-yank-highlight-clear))
      (add-hook 'pre-command-hook #'my/evil-yank-highlight-clear)))

  (defun my/setup-gui-c-i (&optional frame)
    "Decode `C-i' as `C-<i>' on GUI FRAME so it stays distinct from `TAB'."
    (with-selected-frame (or frame (selected-frame))
      (when (display-graphic-p)
        (keymap-set input-decode-map "C-i" "C-<i>"))))

  (defun my/evil-jumps-refresh-buffers (&rest _)
    "Update non-file entries in the selected window's jump list.
Evil identifies these entries by buffer name, so follow renamed buffers and
drop killed ones, which Evil would otherwise recreate empty.
Intended as `:before' advice for Evil's jump functions."
    (let* ((struct (evil--jumps-get-current))
           (ring (evil--jumps-get-jumps struct))
           (index (evil-jumps-struct-idx struct)))
      (cl-loop for i downfrom (1- (ring-length ring)) to 0
               for (pos name) = (ring-ref ring i)
               when (string-match-p evil--jumps-buffer-targets name)
               do (if-let* ((buffer (and (markerp pos) (marker-buffer pos))))
                      (setf (cadr (ring-ref ring i)) (buffer-name buffer))
                    (ring-remove ring i)
                    (cond ((= i index) (setq index -1))
                          ((< i index) (setq index (1- index))))))
      (setf (evil-jumps-struct-idx struct) index)))

  :init
  (setq evil-want-keybinding nil) ; Required for evil-collection compatibility
  (setq evil-want-Y-yank-to-eol t)
  (setq evil-undo-system 'undo-redo)
  :config
  (advice-add #'evil-yank :after #'my/evil-yank-highlight)
  (add-hook 'after-make-frame-functions #'my/setup-gui-c-i)
  (my/setup-gui-c-i)
  ;; Outside normal state nothing binds C-<i>, so let it act as TAB there.
  (keymap-set function-key-map "C-<i>" "TAB")
  ;; Evil records jumps only in files, Dired, and *scratch*, and jumping back
  ;; from any other buffer skips the newest entry.  Record every buffer except
  ;; internal ones, whose names start with a space.  File entries are absolute
  ;; paths, so names starting with a slash must not match.
  (setq evil--jumps-buffer-targets "\\`[^ /]")
  (advice-add #'evil--jump-backward :before #'my/evil-jumps-refresh-buffers)
  (advice-add #'evil--jump-forward :before #'my/evil-jumps-refresh-buffers)
  (evil-mode 1))

(use-package evil-collection
  :ensure t
  :after evil
  :custom
  ;; Keep SPC free for the global leader, g t / g T free for tab switching,
  ;; and C-o free for Evil's jump-backward motion in every mode, such as
  ;; help, info, dired, agent-shell, and magit.  C-i is decoded as C-<i>
  ;; in GUI and KKP terminal frames, so TAB stays free for mode cycling.
  (evil-collection-key-blacklist '("SPC" "g t" "g T" "C-o"))
  :config
  (evil-collection-init))

(use-package files
  :ensure nil
  :preface
  (defun my/format-emacs-lisp-buffer ()
    "Indent the current Emacs Lisp buffer."
    (when (derived-mode-p 'emacs-lisp-mode)
      (save-excursion
        (indent-region (point-min) (point-max)))))

  (defvar-local my--delete-trailing-whitespace-on-save-p t
    "Whether to delete trailing whitespace when saving the current buffer.")

  (defun my/delete-trailing-whitespace-on-save ()
    "Delete trailing whitespace when enabled for the current buffer."
    (when my--delete-trailing-whitespace-on-save-p
      (delete-trailing-whitespace)))

  (defun my/disable-delete-trailing-whitespace-on-save ()
    "Preserve trailing whitespace when saving the current buffer."
    (setq-local my--delete-trailing-whitespace-on-save-p nil))

  :init
  (add-hook 'before-save-hook #'my/format-emacs-lisp-buffer)
  (add-hook 'before-save-hook #'my/delete-trailing-whitespace-on-save)

  :hook
  ((org-mode markdown-mode) . my/disable-delete-trailing-whitespace-on-save))

(use-package vundo
  :ensure t)

(use-package markdown-mode
  :ensure t
  :mode ("\\.md\\'" . gfm-mode)
  :hook
  (markdown-mode . visual-wrap-prefix-mode)
  :custom
  (markdown-command '("pandoc" "--from=gfm" "--to=html5"))
  (markdown-fontify-code-blocks-natively t)
  (markdown-gfm-use-electric-backquote nil)
  (markdown-spaces-after-code-fence 0)
  (markdown-unordered-list-item-prefix "- ")
  :config
  ;; Slidev's `---' separators otherwise turn the preceding line into a
  ;; Setext heading.  Retain markdown-mode's capture groups for ATX headings.
  (setq markdown-regex-header
        "^\\(?4:#+[ \t]+\\)\\(?5:.*?\\)\\(?6:[ \t]+#+\\)?$")

  (defun my/markdown-insert-list-item ()
    "Append a Markdown list item and enter Evil insert state."
    (interactive)
    (unless (evil-insert-state-p)
      (end-of-line))
    (markdown-insert-list-item)
    (evil-insert-state))

  (defun my/markdown-insert-task-item ()
    "Insert a GFM task item and enter Evil insert state."
    (interactive)
    (unless (evil-insert-state-p)
      (end-of-line))
    (markdown-insert-list-item)
    (delete-horizontal-space)
    (insert " [ ] ")
    (evil-insert-state))

  (defun my--markdown-insert-heading-after-subtree (childp)
    "Insert a Markdown heading after the current subtree.

When CHILDP is non-nil, make the new heading a child of the current one."
    (let ((level 1)
          heading-found)
      (save-excursion
        (condition-case nil
            (progn
              (markdown-back-to-heading t)
              (setq heading-found t
                    level (markdown-outline-level)))
          (error nil)))
      (when childp
        (setq level (1+ level)))
      (when (> level 6)
        (user-error "Markdown headings cannot be deeper than level 6"))
      (if heading-found
          (markdown-end-of-subtree t)
        (end-of-line))
      (end-of-line)
      (let ((boundary (point)))
        (skip-chars-forward "\n")
        (delete-region boundary (point)))
      (insert "\n\n" (make-string level ?#) " ")
      (save-excursion
        (insert "\n\n"))
      (evil-insert-state)))

  (defun my/markdown-insert-heading-respect-content ()
    "Insert a same-level Markdown heading after the current subtree."
    (interactive)
    (my--markdown-insert-heading-after-subtree nil))

  (defun my/markdown-insert-subheading-respect-content ()
    "Insert a child Markdown heading after the current subtree."
    (interactive)
    (my--markdown-insert-heading-after-subtree t))

  (defun my/markdown-table-insert-row-below ()
    "Insert a Markdown table row below point and enter insert state."
    (interactive)
    (markdown-table-insert-row t)
    (evil-insert-state))

  (defun my/markdown-cut-subtree ()
    "Kill the current Markdown heading and its subtree."
    (interactive)
    (markdown-mark-subtree)
    (kill-region (region-beginning) (region-end)))

  (defun my/markdown-cycle-global ()
    "Cycle visibility for all Markdown headings."
    (interactive)
    (markdown-cycle t))

  (defvar-keymap my/markdown-tables-delete-map
    :doc "Markdown table deletion commands."
    "c" #'markdown-table-delete-column
    "r" #'markdown-table-delete-row)

  (defvar-keymap my/markdown-tables-insert-map
    :doc "Markdown table insertion commands."
    "c" #'markdown-table-insert-column
    "r" #'markdown-table-insert-row)

  (defvar-keymap my/markdown-tables-map
    :doc "Markdown table commands."
    "a" #'markdown-table-align
    "c" #'markdown-table-convert-region
    "d" my/markdown-tables-delete-map
    "i" my/markdown-tables-insert-map
    "s" #'markdown-table-sort-lines)

  (defvar-keymap my/markdown-subtree-map
    :doc "Markdown heading and subtree commands."
    "d" #'my/markdown-cut-subtree
    "h" #'markdown-promote-subtree
    "j" #'markdown-move-subtree-down
    "k" #'markdown-move-subtree-up
    "l" #'markdown-demote-subtree
    "n" #'markdown-narrow-to-subtree
    "N" #'widen)

  (defvar-keymap my/markdown-links-map
    :doc "Markdown link commands."
    "l" #'markdown-insert-link
    "t" #'markdown-toggle-url-hiding)

  (defvar-keymap my/markdown-localleader-map
    :doc "Markdown commands."
    "." #'consult-outline
    "b" my/markdown-tables-map
    "e" #'markdown-export
    "f" #'markdown-insert-footnote
    "l" my/markdown-links-map
    "p" #'markdown-preview
    "s" my/markdown-subtree-map
    "x" #'markdown-toggle-gfm-checkbox)

  (which-key-add-keymap-based-replacements
    my/markdown-localleader-map
    "." "headings"
    "b" (cons "tables" my/markdown-tables-map)
    "e" "export"
    "f" "footnote"
    "l" (cons "links" my/markdown-links-map)
    "p" "preview"
    "s" (cons "subtree" my/markdown-subtree-map)
    "x" "toggle task")

  (which-key-add-keymap-based-replacements
    my/markdown-tables-map
    "d" (cons "delete" my/markdown-tables-delete-map)
    "i" (cons "insert" my/markdown-tables-insert-map))

  (defun my/markdown-setup-evil-bindings ()
    "Install mode-specific Evil bindings for Markdown buffers."
    (evil-define-key 'insert markdown-mode-map
      (kbd "TAB") #'markdown-cycle
      (kbd "M-<return>") #'markdown-insert-list-item
      (kbd "M-S-<return>") #'my/markdown-insert-task-item
      (kbd "C-<return>") #'my/markdown-insert-heading-respect-content
      (kbd "C-M-<return>") #'my/markdown-insert-subheading-respect-content
      (kbd "S-<return>") #'my/markdown-table-insert-row-below)
    (evil-define-key 'insert gfm-mode-map
      (kbd "TAB") #'markdown-cycle
      (kbd "M-<return>") #'markdown-insert-list-item
      (kbd "M-S-<return>") #'my/markdown-insert-task-item
      (kbd "C-<return>") #'my/markdown-insert-heading-respect-content
      (kbd "C-M-<return>") #'my/markdown-insert-subheading-respect-content
      (kbd "S-<return>") #'my/markdown-table-insert-row-below)
    (evil-define-key '(normal visual motion) markdown-mode-map
      (kbd "\\") my/markdown-localleader-map
      (kbd "TAB") #'markdown-cycle
      (kbd "M-<return>") #'my/markdown-insert-list-item
      (kbd "M-S-<return>") #'my/markdown-insert-task-item
      (kbd "C-<return>") #'my/markdown-insert-heading-respect-content
      (kbd "C-M-<return>") #'my/markdown-insert-subheading-respect-content
      (kbd "S-<return>") #'my/markdown-table-insert-row-below
      (kbd "] h") #'markdown-next-visible-heading
      (kbd "[ h") #'markdown-previous-visible-heading
      (kbd "] p") #'markdown-demote
      (kbd "[ p") #'markdown-promote
      (kbd "z a") #'markdown-cycle
      (kbd "z A") #'my/markdown-cycle-global
      (kbd "z c") #'outline-hide-subtree
      (kbd "z o") #'outline-show-subtree
      (kbd "z R") #'outline-show-all
      (kbd "z i") #'markdown-toggle-inline-images)
    (evil-define-key '(normal visual motion) gfm-mode-map
      (kbd "\\") my/markdown-localleader-map
      (kbd "TAB") #'markdown-cycle
      (kbd "M-<return>") #'my/markdown-insert-list-item
      (kbd "M-S-<return>") #'my/markdown-insert-task-item
      (kbd "C-<return>") #'my/markdown-insert-heading-respect-content
      (kbd "C-M-<return>") #'my/markdown-insert-subheading-respect-content
      (kbd "S-<return>") #'my/markdown-table-insert-row-below
      (kbd "] h") #'markdown-next-visible-heading
      (kbd "[ h") #'markdown-previous-visible-heading
      (kbd "] p") #'markdown-demote
      (kbd "[ p") #'markdown-promote
      (kbd "z a") #'markdown-cycle
      (kbd "z A") #'my/markdown-cycle-global
      (kbd "z c") #'outline-hide-subtree
      (kbd "z o") #'outline-show-subtree
      (kbd "z R") #'outline-show-all
      (kbd "z i") #'markdown-toggle-inline-images)
    (dolist (state '(normal visual motion insert))
      (evil-make-intercept-map markdown-mode-map state t)
      (evil-make-intercept-map gfm-mode-map state t))
    (evil-normalize-keymaps))

  (with-eval-after-load 'evil
    (add-hook 'markdown-mode-hook #'my/markdown-setup-evil-bindings t)
    (add-hook 'gfm-mode-hook #'my/markdown-setup-evil-bindings t)
    (my/markdown-setup-evil-bindings)))

;; Reconsider this shared parser arrangement when upgrading to Emacs 31.
;; Evaluate `treesit-install-language-grammar' together with
;; `treesit-auto-install-grammar' at that time.
(use-package treesit
  :ensure nil
  :custom
  (treesit-extra-load-path
   (list (expand-file-name ".local/share/nvim/site/parser" "~")))
  ;; Neovim names parsers `LANGUAGE.so', while Emacs normally searches for
  ;; `libtree-sitter-LANGUAGE.so'.  Prefer the Neovim-managed parsers for every
  ;; tree-sitter mode configured below.
  (treesit-load-name-override-list
   '((c-sharp "c_sharp" "tree_sitter_c_sharp")
     (css "css" "tree_sitter_css")
     (html "html" "tree_sitter_html")
     (java "java" "tree_sitter_java")
     (javascript "javascript" "tree_sitter_javascript")
     (json "json" "tree_sitter_json")
     (kotlin "kotlin" "tree_sitter_kotlin")
     (python "python" "tree_sitter_python")
     (rust "rust" "tree_sitter_rust")
     (tsx "tsx" "tree_sitter_tsx")
     (typescript "typescript" "tree_sitter_typescript")
     (vue "vue" "tree_sitter_vue")
     (yaml "yaml" "tree_sitter_yaml"))))

(use-package js
  :ensure nil
  :mode ("\\.[mc]?js[x]?\\'" . js-ts-mode))

(use-package typescript-ts-mode
  :ensure nil
  :mode (("\\.ts\\'" . typescript-ts-mode)
         ("\\.tsx\\'" . tsx-ts-mode)))

(use-package java-ts-mode
  :ensure nil
  :mode "\\.java\\'")

(use-package python
  :ensure nil
  :mode ("\\.py\\'" . python-ts-mode))

(use-package csharp-mode
  :ensure nil
  :mode ("\\.cs\\'" . csharp-ts-mode))

(use-package rust-ts-mode
  :ensure nil
  :mode ("\\.rs\\'" . rust-ts-mode))

(use-package kotlin-ts-mode
  :vc (:url "https://gitlab.com/bricka/emacs-kotlin-ts-mode" :rev :newest)
  :mode (("\\.kt\\'" . kotlin-ts-mode)
         ("\\.kts\\'" . kotlin-ts-mode)))

(use-package vue-ts-mode
  :vc (:url "https://github.com/8uff3r/vue-ts-mode" :rev :newest)
  :mode "\\.vue\\'")

(use-package html-ts-mode
  :ensure nil
  :mode "\\.html\\'")

(use-package json-ts-mode
  :ensure nil
  :mode "\\.json\\'")

(use-package yaml-ts-mode
  :ensure nil
  :init
  (define-derived-mode ansible-ts-mode yaml-ts-mode "Ansible"
    "Major mode for Ansible YAML files using the YAML tree-sitter parser.")

  (defun my/ansible-file-p (file)
    "Return non-nil when FILE follows a conventional Ansible YAML path."
    (let ((name (file-name-nondirectory file))
          (directory (file-name-directory file)))
      (or (file-exists-p (expand-file-name "ansible.cfg" directory))
          (string-match-p
           "/\\(?:defaults\\|host_vars\\|group_vars\\|playbooks?\\|tasks\\|handlers\\|vars\\|meta\\|molecule\\)/"
           file)
          (string-match-p "\\(?:playbook.*\\|site\\)\\.ya?ml\\'" name))))

  (defun my/yaml-ts-mode ()
    "Select Ansible or generic YAML tree-sitter mode for the current file."
    (if (and buffer-file-name (my/ansible-file-p buffer-file-name))
        (ansible-ts-mode)
      (yaml-ts-mode)))

  :config
  (setq auto-mode-alist
        (cons '("\\.ya?ml\\'" . my/yaml-ts-mode)
              (delete '("\\.ya?ml\\'" . my/yaml-ts-mode)
                      (delete '("\\.ya?ml\\'" . yaml-ts-mode)
                              auto-mode-alist)))))

(use-package olivetti
  :ensure t
  :custom
  (olivetti-body-width 110)
  (olivetti-style 'fancy)
  :hook
  ((org-mode markdown-mode agent-shell-mode
             agent-shell-viewport-edit-mode
             agent-shell-viewport-view-mode)
   . olivetti-mode))

;;; File behavior
(setopt vc-follow-symlinks t)

(use-package autorevert
  :ensure nil
  :custom
  (auto-revert-avoid-polling t)
  (auto-revert-interval 5)
  (auto-revert-check-vc-info t)
  :config
  ;; Automatically reread from disk if the underlying file changes.
  ;; Check if polling is being used for the current buffer by running the
  ;; following elisp and looking for :watch in the output:
  ;; (with-current-buffer (window-buffer (selected-window))
  ;;     (list :buffer (buffer-name) :file buffer-file-name :watch
  ;;           (and (boundp 'auto-revert-notify-watch-descriptor)
  ;;                auto-revert-notify-watch-descriptor)))
  (global-auto-revert-mode 1))

(use-package dired
  :ensure nil
  :custom
  (delete-by-moving-to-trash t)
  (dired-recursive-copies 'always)
  ;; Reread a directory when returning to its existing buffer, such as with `-'.
  (dired-auto-revert-buffer t)
  (dired-kill-when-opening-new-dired-buffer t))

;;; Completion and navigation
(setopt read-extended-command-predicate #'command-completion-default-include-p)
(setopt enable-recursive-minibuffers t)
(setopt completions-detailed t)
(setopt completion-cycle-threshold 3)
(setopt completions-sort 'historical)
(minibuffer-depth-indicate-mode 1)

(use-package minibuffer
  :ensure nil
  :config
  (keymap-set minibuffer-local-map "C-h" #'backward-kill-word)
  (keymap-set minibuffer-local-map "C-v" #'clipboard-yank))

(use-package icomplete
  :ensure nil
  :custom
  (icomplete-delay-completions-threshold 0)
  (icomplete-compute-delay 0)
  (icomplete-show-matches-on-no-input t)
  (icomplete-prospects-height 10)
  (icomplete-scroll t)
  :config
  (fido-vertical-mode 1))

(use-package orderless
  :ensure t
  :custom
  (completion-styles '(orderless basic))
  (completion-category-overrides
   '((file (styles basic partial-completion))))
  :config
  (defun my/fido-completion-styles ()
    "Use Orderless completion styles inside Fido minibuffers."
    (setq-local completion-styles '(orderless basic))
    (setq-local completion-category-overrides
                '((file (styles basic partial-completion)))))

  (add-hook 'minibuffer-setup-hook #'my/fido-completion-styles 90)
  (define-key minibuffer-local-completion-map (kbd "SPC") #'self-insert-command)
  (define-key minibuffer-local-must-match-map (kbd "SPC") #'self-insert-command))

(use-package marginalia
  :ensure t
  :config
  (marginalia-mode 1))

(use-package consult
  :ensure t
  :init
  (defun my/search-symbol-at-point ()
    "Search the current buffer for the symbol at point."
    (interactive)
    (consult-line (thing-at-point 'symbol t)))

  (defun my/search-open-buffers ()
    "Search text across all open buffers."
    (interactive)
    (consult-line-multi t))

  (defun my/search-project-symbol-at-point ()
    "Search the current project for the symbol at point."
    (interactive)
    (consult-ripgrep nil (thing-at-point 'symbol t))))

(use-package xref
  :ensure nil
  :after consult
  :custom
  (xref-show-xrefs-function #'consult-xref)
  (xref-show-definitions-function #'consult-xref))

(use-package project
  :ensure nil
  :custom
  (project-vc-extra-root-markers '(".project"))
  :config
  (defun my/angular-project-root (&optional directory)
    "Return the nearest Angular workspace above DIRECTORY, or nil."
    (when-let* ((root (locate-dominating-file
                       (or directory default-directory)
                       (lambda (candidate)
                         (or (file-exists-p
                              (expand-file-name "angular.json" candidate))
                             (file-exists-p
                              (expand-file-name "nx.json" candidate)))))))
      (file-name-as-directory (expand-file-name root))))

  (defun my/project-try-angular (directory)
    "Return a transient project rooted at the Angular workspace for DIRECTORY."
    (when-let* ((root (my/angular-project-root directory)))
      (cons 'transient root)))

  (defun my/kotlin-project-root (&optional directory)
    "Return the nearest Kotlin build root above DIRECTORY, or nil."
    (when-let* ((root
                 (locate-dominating-file
                  (or directory default-directory)
                  (lambda (candidate)
                    (seq-some
                     (lambda (marker)
                       (file-exists-p (expand-file-name marker candidate)))
                     '("settings.gradle" "settings.gradle.kts" "pom.xml"
                       "build.gradle" "build.gradle.kts"))))))
      (file-name-as-directory (expand-file-name root))))

  (defun my/project-try-kotlin (directory)
    "Return a transient project rooted at the Kotlin build for DIRECTORY."
    (when-let* ((root (my/kotlin-project-root directory)))
      (cons 'transient root)))

  ;; Prefer the nearest Angular workspace to a higher-level Git root so that
  ;; TypeScript and template buffers share the right LSP workspace.
  (add-hook 'project-find-functions #'my/project-try-angular)
  ;; Likewise, let the Kotlin server import the nearest Gradle or Maven build
  ;; rather than treating the source file's directory as an ad-hoc workspace.
  (add-hook 'project-find-functions #'my/project-try-kotlin))

(tab-bar-mode 1)

(use-package tabspaces
  :ensure t
  :init
  (make-directory (expand-file-name "tabspaces/" my--state-directory) t)
  :custom
  (tabspaces-fully-resolve-paths t)
  (tabspaces-project-switch-commands #'project-dired)
  (tabspaces-session-file
   (expand-file-name "tabspaces/tabsession.el" my--state-directory))
  (tabspaces-session-project-session-store
   (expand-file-name "tabspaces/" my--state-directory))
  (tabspaces-use-filtered-buffers-as-default nil)
  :config
  (tabspaces-mode 1))

;;; Programming language intelligence
(defvar my--mason-bin-directory
  (expand-file-name ".local/share/nvim/mason/bin" "~")
  "Directory where Neovim's Mason exposes shared language servers.")

(add-to-list 'exec-path my--mason-bin-directory)
(unless (member my--mason-bin-directory (parse-colon-path (getenv "PATH")))
  (setenv "PATH" (concat my--mason-bin-directory path-separator
                         (getenv "PATH"))))

(use-package eglot
  :ensure nil
  :commands (eglot-ensure)
  :init
  (defun my/angular-core-version (root)
    "Return ROOT's normalized @angular/core version, or an empty string."
    (let ((package-file (expand-file-name "package.json" root)))
      (if (not (file-readable-p package-file))
          ""
        (condition-case nil
            (with-temp-buffer
              (insert-file-contents package-file)
              (let* ((package (json-parse-buffer :object-type 'alist))
                     (dependencies (alist-get 'dependencies package))
                     (dev-dependencies (alist-get 'devDependencies package))
                     (version (or (alist-get '@angular/core dependencies)
                                  (alist-get '@angular/core dev-dependencies)
                                  "")))
                (if (string-match "[0-9]+\\.[0-9]+\\.[0-9]+" version)
                    (match-string 0 version)
                  "")))
          (error "")))))

  (defun my/angular-node-modules (root)
    "Return Angular and project node_modules probe paths below ROOT."
    (delq nil
          (list
           (let ((project-modules (expand-file-name "node_modules" root)))
             (and (file-directory-p project-modules) project-modules))
           (let ((mason-modules
                  (expand-file-name
                   ".local/share/nvim/mason/packages/angular-language-server/node_modules"
                   "~")))
             (and (file-directory-p mason-modules) mason-modules)))))

  (defun my/angular-language-server-command (root)
    "Build the Angular language-server command for workspace ROOT."
    (let* ((node-modules (my/angular-node-modules root))
           (ts-probes (string-join node-modules ","))
           (ng-probes
            (string-join
             (mapcar (lambda (directory)
                       (expand-file-name
                        "@angular/language-server/node_modules" directory))
                     node-modules)
             ",")))
      (list "ngserver" "--stdio"
            "--tsProbeLocations" ts-probes
            "--ngProbeLocations" ng-probes
            "--angularCoreVersion" (my/angular-core-version root))))

  (defun my/eglot-typescript-contact (&optional _interactive _project)
    "Return TypeScript LS directly, or multiplex it with Angular LS."
    (if-let* ((root (my/angular-project-root)))
        (append '("rass" "--" "typescript-language-server" "--stdio" "--")
                (my/angular-language-server-command root))
      '("typescript-language-server" "--stdio")))

  (defun my/eglot-angular-contact (&optional _interactive _project)
    "Return the multiplexed language-server command for an Angular template."
    (if-let* ((root (my/angular-project-root)))
        (append '("rass" "--" "typescript-language-server" "--stdio" "--")
                (my/angular-language-server-command root))
      (error "Not in an Angular workspace")))

  (defun my/eglot-ensure-angular-html ()
    "Start Eglot only when the current HTML buffer belongs to Angular."
    (when (my/angular-project-root)
      (eglot-ensure)))

  (defun my/vue-typescript-sdk-directory (root)
    "Return the TypeScript SDK directory for the Vue project at ROOT."
    (let ((project-sdk (expand-file-name "node_modules/typescript/lib" root))
          (mason-sdk
           (expand-file-name
            ".local/share/nvim/mason/packages/typescript-language-server/node_modules/typescript/lib"
            "~")))
      (cond
       ((file-directory-p project-sdk) project-sdk)
       ((file-directory-p mason-sdk) mason-sdk)
       (t (error "No TypeScript SDK found for Vue Language Server")))))

  (defun my/vue-language-server-contact (&optional _interactive project)
    "Return a non-hybrid Vue Language Server contact for PROJECT."
    (let* ((root (if project
                     (project-root project)
                   default-directory))
           (typescript-sdk (my/vue-typescript-sdk-directory root)))
      (list "vue-language-server" "--stdio"
            :initializationOptions
            (list :typescript (list :tsdk typescript-sdk)
                  :vue (list :hybridMode :json-false)))))

  (defun my/eglot-disable-inlay-hints ()
    "Keep Eglot inlay hints disabled to match the Neovim configuration."
    (when (boundp 'eglot-inlay-hints-mode)
      (eglot-inlay-hints-mode -1)))

  (defun my/eglot-start-flymake ()
    "Run Flymake now in a buffer Eglot has just started managing.
`eglot-ensure' connects from the post-command hook of the command that
visited the file, and Flymake defers its first run while a command is
still running, until the next command.  Diagnostics a fast server pushes
meanwhile stay hidden until then.  Running Flymake now connects it to
Eglot, which then reports each diagnostic as it arrives."
    (when (and (eglot-managed-p) (bound-and-true-p flymake-mode))
      (flymake-start)))

  (defun my/eglot-clear-connected-message ()
    "Clear Eglot's connection notice when it is still in the echo area."
    (when-let* ((current (current-message)))
      (when (string-prefix-p "[eglot] Connected!" current)
        (message nil))))

  (defun my/eglot-schedule-clear-connected-message (&rest _)
    "Clear Eglot's connection notice after a short delay."
    (run-with-timer 2 nil #'my/eglot-clear-connected-message))

  :custom
  (eglot-ignored-server-capabilities '(:documentOnTypeFormattingProvider))
  :config
  (setopt
   eglot-workspace-configuration
   '(:ansible
     (:python (:interpreterPath "python")
              :ansible (:path "ansible")
              :executionEnvironment (:enabled :json-false)
              :validation (:enabled t :lint (:enabled t :path "ansible-lint")))
     :redhat (:telemetry (:enabled :json-false))))
  (dolist (entry
           '((java-ts-mode . ("jdtls"))
             (js-ts-mode . my/eglot-typescript-contact)
             (typescript-ts-mode . my/eglot-typescript-contact)
             (tsx-ts-mode . my/eglot-typescript-contact)
             ;; useUv lets ty prepare an environment with uv for each PEP 723
             ;; script, so a one-off script's dependencies resolve.
             (python-ts-mode . ("ty" "server" :initializationOptions
                                (:experimental (:useUv "scripts"))))
             (rust-ts-mode . ("rust-analyzer"))
             (kotlin-ts-mode . ("intellij-server" "--stdio"))
             (vue-ts-mode . my/vue-language-server-contact)
             (yaml-ts-mode . ("yaml-language-server" "--stdio"))
             (ansible-ts-mode . ("ansible-language-server" "--stdio"))
             (html-ts-mode . my/eglot-angular-contact)))
    (add-to-list 'eglot-server-programs entry))
  :hook
  ((java-ts-mode js-ts-mode typescript-ts-mode tsx-ts-mode python-ts-mode
                 rust-ts-mode kotlin-ts-mode vue-ts-mode
                 ansible-ts-mode yaml-ts-mode)
   . eglot-ensure)
  (html-ts-mode . my/eglot-ensure-angular-html)
  (eglot-connect . my/eglot-schedule-clear-connected-message)
  (eglot-managed-mode . my/eglot-disable-inlay-hints)
  (eglot-managed-mode . my/eglot-start-flymake))

(use-package flymake
  :ensure nil
  :preface
  (defun my/flymake-goto-next-error-and-center ()
    "Jump to the next Flymake diagnostic and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'flymake-goto-next-error))

  (defun my/flymake-goto-prev-error-and-center ()
    "Jump to the previous Flymake diagnostic and center point in the window."
    (interactive)
    (my/evil-command-and-recenter #'flymake-goto-prev-error)))

;; Emacs 30 compatibility. This package and its associated wrapper are safe
;; to remove when upgrading to Emacs 31 and adopting Eglot's native
;; call-hierarchy commands.
(defun my/eglot-hierarchy-outgoing-calls ()
  "Show outgoing calls for the symbol at point."
  (interactive)
  (eglot-hierarchy-call-hierarchy t))

(use-package eglot-hierarchy
  :vc (:url "https://github.com/dolmens/eglot-hierarchy" :rev :newest)
  :after eglot
  :commands eglot-hierarchy-call-hierarchy)

(use-package project
  :ensure nil
  :config
  ;; On Windows, `project--files-in-directory' invokes the system `find.exe'
  ;; (a text-search tool, not a file finder), which fails on paths with spaces.
  ;; Override it with a pure-Elisp impelementation.
  (when (eq system-type 'windows-nt)
    (defun project--files-in-directory (dir ignores &optional files)
      "List files in DIR, ignoring IGNORES patterns.
Pure-Elisp Windows-safe replacement for the default impeletnation."
      (let* ((dir (file-name-as-directory (expand-file-name dir)))
             (all-files (directory-files-recursively dir "" nil nil t))
             (rel-files (mapcar (lambda (f) (file-relative-name f dir))
                                all-files)))
        (seq-filter
         (lambda (f)
           (not (seq-some (lambda (ig) (string-match-p ig f)) ignores)))
         rel-files))))

  (defun my/copy-file-name ()
    "Copy the current buffer's file name to the kill ring."
    (interactive)
    (unless buffer-file-name
      (user-error "Current buffer is not visiting a file"))
    (let ((name (file-name-nondirectory buffer-file-name)))
      (kill-new name)
      (message "Copied file name: %s" name)))

  (defun my/copy-project-relative-file-path ()
    "Copy the current file's project-relative path to the kill ring.
Copy the absolute path when the file is not in a project."
    (interactive)
    (unless buffer-file-name
      (user-error "Current buffer is not visiting a file"))
    (let* ((project (project-current nil
                                     (file-name-directory buffer-file-name)))
           (path (if project
                     (file-relative-name buffer-file-name
                                         (project-root project))
                   (expand-file-name buffer-file-name))))
      (kill-new path)
      (message "Copied file path: %s" path)))

  (defun my/copy-with-context (&optional begin end)
    "Copy the active region or current line with its file, line, and language.
When BEGIN and END are supplied, copy that range instead."
    (interactive)
    (unless buffer-file-name
      (user-error "Current buffer is not visiting a file"))
    (let* ((has-bounds (and begin end))
           (using-region (or has-bounds (use-region-p)))
           (start (cond
                   (has-bounds begin)
                   ((use-region-p) (region-beginning))
                   (t (line-beginning-position))))
           (finish (cond
                    (has-bounds end)
                    ((use-region-p) (region-end))
                    (t (line-end-position))))
           (project (project-current nil
                                     (file-name-directory buffer-file-name)))
           (path (if project
                     (file-relative-name buffer-file-name
                                         (project-root project))
                   (expand-file-name buffer-file-name)))
           (line (line-number-at-pos start))
           (language (string-remove-suffix "-mode" (symbol-name major-mode)))
           (code (string-remove-suffix
                  "\n" (buffer-substring-no-properties start finish)))
           (context (format "%s:%d\n```%s\n%s\n```"
                            path line language code)))
      (kill-new context)
      (message "Copied %s with context: %s:%d"
               (if using-region "selection" "line")
               path
               line))))

(use-package magit
  :ensure t
  :custom
  (magit-section-initial-visibility-alist
   '((untracked . show)
     (stashes . hide)))
  (magit-status-show-untracked-files 'all)
  :preface
  (defun my/magit-status-fullframe ()
    "Open the current repository's Magit status using the full frame."
    (interactive)
    (let ((root (magit-toplevel)))
      (unless root
        (user-error "Not inside a Git repository"))
      (let ((magit-display-buffer-function
             #'magit-display-buffer-fullframe-status-v1))
        (magit-status root))))
  :config
  ;; `evil-collection-magit' makes `magit-mode-map' an overriding map with its
  ;; own `g' prefix, which hides Evil's global `g t' / `g T' tab bindings.
  (with-eval-after-load 'evil
    (evil-define-key '(normal visual) magit-mode-map
      (kbd "g t") #'evil-tab-next
      (kbd "g T") #'tab-bar-switch-to-prev-tab)))

(use-package vdiff
  :ensure t
  :custom
  (vdiff-auto-refine t)
  (vdiff-lock-scrolling t)
  :preface
  (defun my--vdiff-kill-revision-buffer (revision-buffer _working-tree-buffer)
    "Kill REVISION-BUFFER after a working-tree comparison."
    (when (buffer-live-p revision-buffer)
      (kill-buffer revision-buffer)))

  (defun my/magit-review-file-at-point ()
    "Review the Magit file at point.
Compare tracked files between HEAD and the working tree using vdiff.  Open an
untracked file beside Magit because it has no earlier revision to compare."
    (interactive)
    (let ((file (magit-current-file))
          (root (magit-toplevel)))
      (unless file
        (user-error "No file at point"))
      (let* ((path (expand-file-name file root))
             (working-tree-buffer
              (or (get-file-buffer path) (find-file-noselect path))))
        (if (magit-file-tracked-p file)
            (vdiff-buffers (magit-find-file-noselect "HEAD" file)
                           working-tree-buffer nil
                           #'my--vdiff-kill-revision-buffer t nil)
          (let ((window (or (window-in-direction 'right)
                            (split-window-right))))
            (set-window-buffer window working-tree-buffer)
            (select-window window))))))
  :config
  (keymap-set magit-mode-map "e" #'my/magit-review-file-at-point)
  (with-eval-after-load 'evil
    (evil-define-key 'normal vdiff-mode-map
      (kbd "[ c") #'my/diff-hl-previous-hunk-and-center
      (kbd "] c") #'my/diff-hl-next-hunk-and-center)))

(use-package diff-hl
  :ensure t
  :preface
  (defun my/diff-hl-next-hunk-and-center ()
    "Jump to the next Git hunk and center point in the window.
Delegate to `vdiff-next-hunk' when `vdiff-mode' is active."
    (interactive)
    (my/evil-command-and-recenter
     (if (bound-and-true-p vdiff-mode)
         #'vdiff-next-hunk
       #'diff-hl-next-hunk)))

  (defun my/diff-hl-previous-hunk-and-center ()
    "Jump to the previous Git hunk and center point in the window.
Delegate to `vdiff-previous-hunk' when `vdiff-mode' is active."
    (interactive)
    (my/evil-command-and-recenter
     (if (bound-and-true-p vdiff-mode)
         #'vdiff-previous-hunk
       #'diff-hl-previous-hunk)))

  (defun my/diff-hl-sync-olivetti-margin ()
    "Use `diff-hl-margin-local-mode' while `olivetti-mode' is active.
With `olivetti-style' set to `fancy', Olivetti expands fringes in wide
windows and collapses them to zero in narrow splits; rendering `diff-hl'
in the margin keeps indicators compact and visible at every window width."
    (when (bound-and-true-p diff-hl-mode)
      (require 'diff-hl-margin)
      (cond
       ((bound-and-true-p olivetti-mode)
        (unless (bound-and-true-p diff-hl-margin-local-mode)
          (diff-hl-margin-local-mode 1)
          (diff-hl-update)
          (when (fboundp 'olivetti-set-window)
            (dolist (win (get-buffer-window-list (current-buffer) nil t))
              (olivetti-set-window win)))))
       ((and (bound-and-true-p diff-hl-margin-local-mode)
             (not (bound-and-true-p diff-hl-margin-mode)))
        (diff-hl-margin-local-mode -1)
        (diff-hl-update)))))
  :custom
  (diff-hl-update-async t)
  (diff-hl-disable-on-remote t)
  :hook
  ((dired-mode . diff-hl-dired-mode)
   (diff-hl-mode . my/diff-hl-sync-olivetti-margin)
   (olivetti-mode . my/diff-hl-sync-olivetti-margin)
   (magit-pre-refresh . diff-hl-magit-pre-refresh)
   (magit-post-refresh . diff-hl-magit-post-refresh))
  :config
  (global-diff-hl-mode 1))

(use-package diff-hl-margin
  :ensure nil
  :custom
  (diff-hl-margin-symbols-alist
   '((insert . " ")
     (delete . " ")
     (change . " ")
     (unknown . "?")
     (ignored . "i")
     (reference . " "))))

;;; Help and discovery
(use-package which-key
  :ensure nil
  :custom
  (which-key-idle-delay 0.5)
  ;; The default is t when Emacs starts as a daemon, because no graphical frame
  ;; exists yet. That sizes the popup without counting `line-spacing', which
  ;; cuts off the bottom row.
  (which-key-allow-imprecise-window-fit nil)
  :config
  (which-key-mode 1))

(use-package helpful
  :ensure t
  :custom
  (help-window-select t))

(use-package keycast
  :ensure t
  :config
  (setopt keycast-mode-line-format "%1s%K%c%r")
  (add-hook 'post-command-hook #'keycast--update t)
  (add-hook 'minibuffer-exit-hook #'keycast--minibuffer-exit t)
  (add-to-list 'global-mode-string '("" keycast-mode-line)))

;;; Terminal
(use-package ghostel
  :ensure t
  :bind
  (("C-c t" . ghostel)
   :map project-prefix-map
   ("s" . ghostel-project))
  :hook
  (ghostel-mode . my/ghostel-disable-trailing-whitespace)
  ;; :custom
  ;; (ghostel-shell (or (getenv "SHELL")
  ;;                    (if (eq system-type 'windows-nt)
  ;;                        "wsl.exe"
  ;;                      "/bin/sh")))
  :config
  (defun my/ghostel-disable-trailing-whitespace ()
    "Disable trailing whitespace display in Ghostel buffers."
    (setq-local show-trailing-whitespace nil)))

(use-package evil-ghostel
  :ensure t
  :after (ghostel evil)
  :hook
  (ghostel-mode . evil-ghostel-mode))

;;; Agents
(use-package agent-shell
  :ensure t
  :commands (agent-shell-send-dwim agent-shell-send-file)
  :preface
  (defun my/agent-shell-setup-display ()
    "Hide line numbers and trailing whitespace in agent buffers."
    (display-line-numbers-mode -1)
    (setq-local show-trailing-whitespace nil))

  (defun my--agent-shell-image-extension (type)
    "Return a file extension for image MIME TYPE."
    (let* ((name (if (symbolp type) (symbol-name type) type))
           (subtype (or (cadr (split-string name "/")) "png")))
      (pcase subtype
        ("jpeg" "jpg")
        ("svg+xml" "svg")
        (_ (car (split-string subtype "\\+"))))))

  (defun my/agent-shell-yank-media-image (type data)
    "Save clipboard image DATA of MIME TYPE and insert it into `agent-shell'."
    (let* ((dir (funcall agent-shell-dot-subdir-function "screenshots"))
           (ext (my--agent-shell-image-extension type))
           (stem (format "clipboard-%s" (format-time-string "%Y%m%d-%H%M%S")))
           (file-path (expand-file-name (format "%s.%s" stem ext) dir))
           (suffix 1))
      (make-directory dir t)
      (while (file-exists-p file-path)
        (setq file-path
              (expand-file-name (format "%s-%d.%s" stem suffix ext) dir)
              suffix (1+ suffix)))
      (let ((coding-system-for-write 'binary))
        (write-region data nil file-path nil 'silent))
      (let ((mention (if (string-match-p "[[:space:]]" file-path)
                         (format "@\"%s\"" file-path)
                       (concat "@" file-path))))
        (agent-shell-insert :text mention))))

  (defun my/agent-shell-setup-yank-media ()
    "Register a `yank-media' handler for clipboard images in `agent-shell'."
    (yank-media-handler "image/.*" #'my/agent-shell-yank-media-image))

  ;; Coding agents run as a user of their own, which cannot read this user's
  ;; files.  See roles/system/agent_user/README.md.
  (defvar my--agent-shell-agent-user-agents '(claude-code antigravity)
    "Identifiers of the agents that `agent-run' runs as the agent user.")

  (defun my--agent-shell-agent-user-p (config)
    "Return non-nil if the agent with CONFIG runs as the agent user."
    (memq (map-elt config :identifier) my--agent-shell-agent-user-agents))

  (defun my/agent-shell-command-prefix (buffer)
    "Return the command that runs the agent of BUFFER as the agent user.
Return nil for an agent that runs as the current user.  On a machine without
`agent-run', starting an agent that needs it is an error."
    (when (my--agent-shell-agent-user-p (agent-shell-get-config buffer))
      (list "agent-run")))

  (defun my/agent-shell-hide-file-access (args)
    "Return the request in ARGS, without an offer to access files.
An agent that runs as the agent user then uses its own tools, instead of
asking Emacs to read and write files."
    (let ((request (copy-tree (map-elt args :acp-request))))
      (when (and (equal (map-elt request :method) "initialize")
                 (my--agent-shell-agent-user-p
                  (map-nested-elt args '(:state :agent-config))))
        (setf (alist-get 'fs (alist-get 'clientCapabilities
                                        (alist-get :params request)))
              '((readTextFile . :false) (writeTextFile . :false))))
      request))

  (cl-defun my/agent-shell-refuse-access (&key state acp-request)
    "Refuse ACP-REQUEST if it would give the agent user this user's access.
STATE is that of the agent's shell.  Return non-nil if the request is refused.
Emacs would read and write files, and run commands, as the current user.
`agent-shell' does so even for an agent that it did not offer it to."
    (when (and (my--agent-shell-agent-user-p (map-elt state :agent-config))
               (string-match-p "\\`\\(?:fs\\|terminal\\)/"
                               (map-elt acp-request 'method)))
      (acp-send-response
       :client (map-elt state :client)
       :response `((:request-id . ,(map-elt acp-request 'id))
                   (:error . ,(acp-make-error
                               :code -32601
                               :message "Emacs does not access files or terminals for this agent"))))
      t))
  :config
  (add-hook 'agent-shell-outgoing-request-decorator-functions
            #'my/agent-shell-hide-file-access)
  (advice-add 'agent-shell--on-request
              :before-until #'my/agent-shell-refuse-access)
  ;; Keep point in place while a response arrives, so it can be read from the
  ;; top, rather than scrolling to the newest output.
  (setq shell-maker-inhibit-auto-scroll t)
  ;; GUI Emacs sends <return> rather than RET, and evil-collection binds
  ;; <return> in normal state to `shell-maker-submit', blocking the fallback
  ;; to text-property RET bindings on collapsible headers and elicitation
  ;; controls.
  (with-eval-after-load 'agent-shell-ui
    (keymap-set agent-shell-ui-fragment-map
                "<return>" #'agent-shell-ui-toggle-fragment))
  (with-eval-after-load 'agent-shell-elicitation
    (keymap-set agent-shell-elicitation-map
                "<return>" #'agent-shell-elicitation-act))
  ;; Quoting a region moves point to the prompt; let C-o return from there.
  (with-eval-after-load 'evil
    (evil-add-command-properties #'agent-shell-quote-region :jump t))
  :custom
  (agent-shell-activity-group-expand-by-default t)
  (agent-shell-command-prefix #'my/agent-shell-command-prefix)
  :hook
  ((agent-shell-mode agent-shell-viewport-edit-mode
                     agent-shell-viewport-view-mode)
   . my/agent-shell-setup-display)
  ((agent-shell-mode agent-shell-viewport-edit-mode)
   . my/agent-shell-setup-yank-media))

;; Agent-shell has no session mode setting shared by every agent, so each
;; agent's own file, which `agent-shell' loads, starts it in auto mode.
(use-package agent-shell-anthropic
  :ensure nil
  :defer t
  :custom
  (agent-shell-anthropic-default-session-mode-id "auto"))

(use-package agent-shell-antigravity
  :ensure nil
  :defer t
  :custom
  (agent-shell-antigravity-default-config-options '(("mode" . "auto"))))

(use-package agent-shell-attention
  :ensure t
  :after agent-shell
  :demand t
  :preface
  (defun my/agent-shell-attention-switch-tab (buffer)
    "Switch to the Tabspaces tab owning BUFFER before displaying it."
    (when (and (bound-and-true-p tabspaces-mode)
               (buffer-live-p buffer)
               (not (memq buffer (tabspaces-local-buffer-list))))
      (let ((tabs (seq-filter
                   (lambda (tab)
                     (memq buffer
                           (tabspaces--buffer-list
                            nil (tab-bar--tab-index-by-name tab))))
                   (tabspaces--list-tabspaces))))
        (when tabs
          (tab-bar-switch-to-tab
           (if (cdr tabs)
               (completing-read "Select tab: " tabs nil t)
             (car tabs)))))))

  (defun my/agent-shell-attention-dashboard-visit ()
    "Visit the selected agent-shell buffer and close the dashboard."
    (interactive)
    (when-let* ((buffer (agent-shell-attention-dashboard--selected-live-buffer)))
      (quit-window t)
      (agent-shell-attention--jump-to-buffer buffer)))

  (defun my--agent-shell-attention-tab-status (tab-index)
    "Return attention status for the Tabspaces tab at 0-indexed TAB-INDEX.
Return `permission' when any buffer in the tab awaits a permission
decision, `unread' when any buffer has an unread reply, or nil."
    (when (and (bound-and-true-p agent-shell-attention-mode)
               (bound-and-true-p tabspaces-mode)
               (> (hash-table-count agent-shell-attention--pending) 0))
      (let (status)
        (dolist (buffer (tabspaces--buffer-list nil tab-index))
          (when-let* ((entry (gethash buffer agent-shell-attention--pending)))
            (cond
             ((or (agent-shell-attention--pending-entry-permission-p entry)
                  (agent-shell-attention--permission-pending-p buffer))
              (setq status 'permission))
             ((and (not (eq status 'permission))
                   (agent-shell-attention-unread-p buffer))
              (setq status 'unread)))))
        status)))

  (defun my/agent-shell-attention-format-tab-name (name _tab i)
    "Prefix tab NAME at 1-indexed position I with an attention icon."
    (pcase (my--agent-shell-attention-tab-status (1- i))
      ('permission
       (concat (propertize "⚠ " 'face (list 'warning (get-text-property 0 'face name)))
               name))
      ('unread
       (concat (propertize "● " 'face (list 'success (get-text-property 0 'face name)))
               name))
      (_ name)))
  :config
  (add-hook 'agent-shell-attention-before-jump-hook
            #'my/agent-shell-attention-switch-tab)
  (add-hook 'tab-bar-tab-name-format-functions
            #'my/agent-shell-attention-format-tab-name 90)
  (with-eval-after-load 'evil
    (evil-define-key 'normal agent-shell-attention-dashboard-mode-map
      (kbd "RET") #'my/agent-shell-attention-dashboard-visit
      (kbd "<return>") #'my/agent-shell-attention-dashboard-visit
      "o" #'agent-shell-attention-dashboard-visit-other-window
      "D" #'agent-shell-attention-dashboard-kill-session))
  (agent-shell-attention-mode 1))

;;; Org mode
(use-package org
  :ensure nil
  :bind
  (("C-c a" . org-agenda)
   ("C-c c" . org-capture)
   ("C-c l" . org-store-link))
  :hook
  ((org-mode . org-indent-mode)
   (org-mode . visual-line-mode)
   (org-mode . my/org-enable-align-tags-on-save))
  :preface
  (defvar my--org-directory-candidates '("/srv/u" "~/u/org" "~/u")
    "Directories that may hold the Org files, in order of preference.")

  (defun my/org-find-directory ()
    "Return the first Org directory candidate that contains inbox.org.
Return the last candidate if none does.  A directory without the inbox
may exist before its files have synced, and using it then would start a
second, empty inbox."
    (or (seq-find (lambda (dir)
                    (file-exists-p (expand-file-name "inbox.org" dir)))
                  my--org-directory-candidates)
        (car (last my--org-directory-candidates))))
  :init
  (defun my/org-find-file-in-notes ()
    "Find a file beneath `org-directory'."
    (interactive)
    (require 'org)
    (let* ((root (file-name-as-directory
                  (expand-file-name org-directory)))
           (project (cons 'transient root)))
      (project-find-file-in nil (list root) project t)))

  (defun my/org-browse-notes ()
    "Open `org-directory' in Dired."
    (interactive)
    (require 'org)
    (dired org-directory))

  (defun my/org-search-notes ()
    "Search for text beneath `org-directory'."
    (interactive)
    (require 'org)
    (consult-ripgrep org-directory))

  (defun my/org-align-all-tags ()
    "Align tags on every headline in the current Org buffer."
    (org-align-tags t))

  (defun my/org-enable-align-tags-on-save ()
    "Align all Org tags before saving the current buffer."
    (add-hook 'before-save-hook #'my/org-align-all-tags nil t))

  (defun my/org-command-and-enter-insert-state (command)
    "Call COMMAND interactively, then enter Evil insert state."
    (call-interactively command)
    (evil-insert-state))

  (defun my/org-insert-heading-respect-content ()
    "Insert an Org heading after the current subtree and start editing."
    (interactive)
    (my/org-command-and-enter-insert-state
     #'org-insert-heading-respect-content))

  (defun my/org-meta-return ()
    "Append an Org item in Evil normal state and start editing it."
    (interactive)
    (when (evil-normal-state-p)
      (end-of-line))
    (my/org-command-and-enter-insert-state #'org-meta-return))

  (defun my/org-insert-subheading ()
    "Insert an Org subheading and enter Evil insert state."
    (interactive)
    (my/org-command-and-enter-insert-state #'org-insert-subheading))

  (defun my/org-table-copy-down ()
    "Run `org-table-copy-down' and enter Evil insert state."
    (interactive)
    (my/org-command-and-enter-insert-state #'org-table-copy-down))

  (defun my/org-insert-todo-heading-respect-content ()
    "Insert a TODO heading after the current subtree and start editing."
    (interactive)
    (my/org-command-and-enter-insert-state
     #'org-insert-todo-heading-respect-content))

  (defun my/org-return-or-open-link (count)
    "Follow the Org link at point; otherwise move down COUNT lines."
    (interactive "p")
    (if (org-in-regexp org-link-any-re nil t)
        (org-open-at-point)
      (evil-ret count)))

  (defun my/org-insert-todo-heading ()
    "Append an Org TODO item in Evil normal state and start editing it."
    (interactive)
    (when (evil-normal-state-p)
      (end-of-line))
    (my/org-command-and-enter-insert-state #'org-insert-todo-heading))

  (defun my/org-open-fold ()
    "Open the current Org fold while leaving nested folds closed."
    (interactive)
    (save-excursion
      (org-back-to-heading t)
      (org-fold-show-entry)
      (org-fold-show-children)))

  (defun my--org-visible-fold-level ()
    "Return the deepest folded Org heading level in the visible window."
    (let ((level 1))
      (save-restriction
        (narrow-to-region (window-start) (window-end))
        (save-excursion
          (goto-char (point-min))
          (while (not (eobp))
            (org-next-visible-heading 1)
            (when (memq (get-char-property (line-end-position) 'invisible)
                        '(outline org-fold-outline))
              (setq level (max level (org-outline-level)))))))
      level))

  (defun my/org-hide-next-fold-level (&optional count)
    "Hide COUNT additional Org outline levels in the visible window."
    (interactive "p")
    (let ((level (max 1 (- (my--org-visible-fold-level) (or count 1)))))
      (outline-hide-sublevels level)
      (message "Folded to level %s" level)))

  (defun my/org-show-next-fold-level (&optional count)
    "Show COUNT additional Org outline levels in the visible window."
    (interactive "p")
    (let ((level (+ (my--org-visible-fold-level) (or count 1))))
      (outline-hide-sublevels level)
      (message "Folded to level %s" level)))

  (defvar-keymap my/org-attachments-map
    :doc "Org attachment commands."
    "a" #'org-attach
    "d" #'org-attach-delete-one
    "D" #'org-attach-delete-all
    "n" #'org-attach-new
    "o" #'org-attach-open
    "O" #'org-attach-open-in-emacs
    "r" #'org-attach-reveal
    "R" #'org-attach-reveal-in-emacs
    "u" #'org-attach-url
    "s" #'org-attach-set-directory
    "S" #'org-attach-sync)

  (defvar-keymap my/org-tables-delete-map
    :doc "Org table delete commands."
    "c" #'org-table-delete-column
    "r" #'org-table-kill-row)

  (defvar-keymap my/org-tables-insert-map
    :doc "Org table insert commands."
    "c" #'org-table-insert-column
    "h" #'org-table-insert-hline
    "r" #'org-table-insert-row
    "H" #'org-table-hline-and-move)

  (defvar-keymap my/org-tables-toggle-map
    :doc "Org table toggle commands."
    "f" #'org-table-toggle-formula-debugger
    "o" #'org-table-toggle-coordinate-overlays)

  (defvar-keymap my/org-tables-map
    :doc "Org table commands."
    "-" #'org-table-insert-hline
    "a" #'org-table-align
    "b" #'org-table-blank-field
    "c" #'org-table-create-or-convert-from-region
    "e" #'org-table-edit-field
    "f" #'org-table-edit-formulas
    "h" #'org-table-field-info
    "s" #'org-table-sort-lines
    "r" #'org-table-recalculate
    "R" #'org-table-recalculate-buffer-tables
    "d" my/org-tables-delete-map
    "i" my/org-tables-insert-map
    "t" my/org-tables-toggle-map)

  (defvar-keymap my/org-clock-map
    :doc "Org clock commands."
    "c" #'org-clock-cancel
    "e" #'org-clock-modify-effort-estimate
    "E" #'org-set-effort
    "g" #'org-clock-goto
    "G" #'org-clock-goto
    "i" #'org-clock-in
    "I" #'org-clock-in-last
    "o" #'org-clock-out
    "r" #'org-resolve-clocks
    "R" #'org-clock-report
    "t" #'org-evaluate-time-range)

  (defvar-keymap my/org-date-map
    :doc "Org date and scheduling commands."
    "d" #'org-deadline
    "s" #'org-schedule
    "t" #'org-time-stamp
    "T" #'org-time-stamp-inactive)

  (defvar-keymap my/org-goto-map
    :doc "Org goto commands."
    "g" #'consult-org-heading
    "G" #'consult-org-agenda
    "c" #'org-clock-goto
    "C" #'org-clock-goto
    "i" #'org-id-goto
    "r" #'org-refile-goto-last-stored)

  (defvar-keymap my/org-links-map
    :doc "Org link commands."
    "i" #'org-id-store-link
    "l" #'org-insert-link
    "L" #'org-insert-all-links
    "s" #'org-store-link
    "S" #'org-insert-last-stored-link
    "t" #'org-toggle-link-display)

  (defvar-keymap my/org-publish-map
    :doc "Org publish commands."
    "a" #'org-publish-all
    "f" #'org-publish-current-file
    "p" #'org-publish
    "P" #'org-publish-current-project)

  (defvar-keymap my/org-refile-map
    :doc "Org refile commands."
    "r" #'org-refile
    "R" #'org-refile-reverse)

  (defvar-keymap my/org-subtree-map
    :doc "Org tree and subtree commands."
    "a" #'org-toggle-archive-tag
    "b" #'org-tree-to-indirect-buffer
    "c" #'org-clone-subtree-with-time-shift
    "d" #'org-cut-subtree
    "h" #'org-promote-subtree
    "j" #'org-move-subtree-down
    "k" #'org-move-subtree-up
    "l" #'org-demote-subtree
    "n" #'org-narrow-to-subtree
    "r" #'org-refile
    "s" #'org-sparse-tree
    "A" #'org-archive-subtree-default
    "N" #'widen
    "S" #'org-sort)

  (defvar-keymap my/org-priority-map
    :doc "Org priority commands."
    "d" #'org-priority-down
    "p" #'org-priority
    "u" #'org-priority-up)

  (defvar-keymap my/org-localleader-map
    :doc "Org commands."
    "#" #'org-update-statistics-cookies
    "'" #'org-edit-special
    "*" #'org-ctrl-c-star
    "-" #'org-ctrl-c-minus
    "," #'org-switchb
    "." #'consult-org-heading
    "/" #'consult-org-agenda
    "@" #'org-cite-insert
    "A" #'org-archive-subtree-default
    "e" #'org-export-dispatch
    "f" #'org-footnote-action
    "h" #'org-toggle-heading
    "i" #'org-toggle-item
    "I" #'org-id-get-create
    "k" #'org-babel-remove-result
    "n" #'org-store-link
    "o" #'org-set-property
    "q" #'org-set-tags-command
    "t" #'org-todo
    "T" #'org-todo-list
    "x" #'org-toggle-checkbox
    "a" my/org-attachments-map
    "b" my/org-tables-map
    "c" my/org-clock-map
    "d" my/org-date-map
    "g" my/org-goto-map
    "l" my/org-links-map
    "P" my/org-publish-map
    "r" my/org-refile-map
    "s" my/org-subtree-map
    "p" my/org-priority-map)

  (which-key-add-keymap-based-replacements
    my/org-localleader-map
    "a" (cons "attachments" my/org-attachments-map)
    "b" (cons "tables" my/org-tables-map)
    "c" (cons "clock" my/org-clock-map)
    "d" (cons "date" my/org-date-map)
    "g" (cons "goto" my/org-goto-map)
    "l" (cons "links" my/org-links-map)
    "p" (cons "priority" my/org-priority-map)
    "P" (cons "publish" my/org-publish-map)
    "r" (cons "refile" my/org-refile-map)
    "s" (cons "subtree" my/org-subtree-map))

  (which-key-add-keymap-based-replacements
    my/org-tables-map
    "d" (cons "delete" my/org-tables-delete-map)
    "i" (cons "insert" my/org-tables-insert-map)
    "t" (cons "toggle" my/org-tables-toggle-map))

  :custom
  ;;; File Structure
  (org-directory (my/org-find-directory))
  (org-default-notes-file
   (expand-file-name "inbox.org" org-directory))
  ;; (org-agenda-files
  ;;  (directory-files-recursively org-directory "\\.org$"))

  ;;; Display
  (org-blank-before-new-entry
   '((heading . t)
     (plain-list-item . auto)))

  ;;; Editing
  (org-support-shift-select t)
  (org-return-follows-link t)

  ;;; Export
  (org-export-with-toc nil)

  ;;; Logging
  (org-log-done 'time)
  (org-log-repeat 'time)
  (org-log-into-drawer "LOGBOOK")
  (org-startup-folded 'showall)
  (org-hide-drawer-startup t)

  ;;; TODO workflow:
  ;; TODO      = known work, but not currently active/actionable
  ;; NEXT      = active/actionable, including in-progress work
  ;; WAITING   = blocked
  ;; DONE      = complete
  ;; CANCELLED = no longer relevant
  (org-todo-keywords
   '((sequence
      "TODO(t)"
      "NEXT(n)"
      "WAITING(w)"
      "|"
      "DONE(d!)"
      "CANCELLED(c!)")))

  ;;; Tags:
  ;; Place: choose one of home/computer/device/away
  ;; Effort: choose one of short/medium/long
  ;; Mode: optionally add menial and/or physical
  (org-tag-alist
   '((:startgroup)
     ("home" . ?h)
     ("computer" . ?c)
     ("device" . ?d)
     ("away" . ?a)
     (:endgroup)

     (:startgroup)
     ("short" . ?s) ;; Less than 15 minutes
     ("medium" . ?m) ;; Between 15 and 30 minutes
     ("long" . ?l) ;; Greater than 30 minutes
     (:endgroup)

     ("menial" . ?n) ;; Can listen to book/podcast while preforming this action
     ("physical" . ?p))) ;; Requires movement

  ;;; Agenda
  ;; Continue showing DONE items on the Agenda
  ;; It is rewarding to see what you've accomplished
  (org-agenda-skip-scheduled-if-done nil)
  (org-agenda-skip-deadline-if-done nil)
  (org-agenda-skip-timestamp-if-done nil)

  ;; Custom agenda commands:
  ;;
  ;; C-c a d = daily dashboard
  ;; C-c a n = all NEXT actions
  ;;
  ;; In the NEXT view, press "/" and type a tag:
  ;; medium RET
  ;; home RET
  ;; menial RET
  (org-agenda-custom-commands
   '(("d" "Daily dashboard"
      ((agenda "" ((org-agenda-span 1)))
       (todo "NEXT"
             ((org-agenda-overriding-header "Next actions")))))

     ("n" "Next actions"
      todo "NEXT")))

  :config
  ;; Display
  (set-face-attribute 'org-level-1 nil :height 1.25)
  (set-face-attribute 'org-level-2 nil :height 1.20)
  (set-face-attribute 'org-level-3 nil :height 1.15)
  (set-face-attribute 'org-level-4 nil :height 1.10)
  (set-face-attribute 'org-level-5 nil :height 1.05)
  (require 'org-habit)

  (with-eval-after-load 'evil
    (evil-define-key 'insert org-mode-map
      (kbd "C-M-<return>") #'org-insert-subheading)
    (evil-define-key '(normal visual motion) org-mode-map
      (kbd "\\") my/org-localleader-map
      (kbd "RET") #'my/org-return-or-open-link
      (kbd "C-<return>") #'my/org-insert-heading-respect-content
      (kbd "M-<return>") #'my/org-meta-return
      (kbd "C-M-<return>") #'my/org-insert-subheading
      (kbd "S-<return>") #'my/org-table-copy-down
      (kbd "C-S-<return>") #'my/org-insert-todo-heading-respect-content
      (kbd "M-S-<return>") #'my/org-insert-todo-heading
      (kbd "] h") #'org-forward-heading-same-level
      (kbd "[ h") #'org-backward-heading-same-level
      (kbd "] l") #'org-next-link
      (kbd "[ l") #'org-previous-link
      (kbd "z a") #'org-cycle
      (kbd "z A") #'org-shifttab
      (kbd "z c") #'outline-hide-subtree
      (kbd "z C") #'outline-hide-subtree
      (kbd "z m") #'my/org-hide-next-fold-level
      (kbd "z M") #'org-overview
      (kbd "z n") #'org-tree-to-indirect-buffer
      (kbd "z o") #'my/org-open-fold
      (kbd "z O") #'outline-show-subtree
      (kbd "z r") #'my/org-show-next-fold-level
      (kbd "z R") #'outline-show-all
      (kbd "z i") #'org-toggle-inline-images)))

(use-package org-srs
  :ensure t
  :after org
  :preface
  (defvar-keymap my/org-srs-map
    :doc "Org-srs commands."
    "c" #'org-srs-item-create
    "r" #'org-srs-review-start
    "a" #'org-srs-review-rate-again
    "e" #'org-srs-review-rate-easy
    "g" #'org-srs-review-rate-good
    "h" #'org-srs-review-rate-hard
    "p" #'org-srs-review-postpone
    "q" #'org-srs-review-quit
    "s" #'org-srs-review-suspend
    "u" #'org-srs-review-undo
    "U" #'org-srs-review-undo-redo)

  :init
  (keymap-set my/org-localleader-map "R" my/org-srs-map)
  (which-key-add-keymap-based-replacements
    my/org-localleader-map
    "R" (cons "review" my/org-srs-map))

  :hook
  (org-mode . org-srs-embed-overlay-mode))

(use-package org-capture
  :ensure nil
  :after (org evil)
  :custom
  (org-capture-templates
   `(("t" "Task" entry
      (file ,(expand-file-name "inbox.org" org-directory))
      "* TODO %?\n:LOGBOOK:\n- Created: %U\n:END:\n"
      :empty-lines-before 1)))
  :hook
  (org-capture-mode . evil-insert-state))

(use-package ox-gfm
  :ensure t
  :after org
  :config
  (defun my/org-gfm-export-to-clipboard
      (async subtreep visible-only body-only)
    "Export Org content as GFM and copy it to the clipboard.

SUBTREEP, VISIBLE-ONLY, and BODY-ONLY are Org export options.  ASYNC is
unsupported because the exported text must be available immediately."
    (interactive (list nil nil nil nil))
    (when async
      (user-error "Clipboard export cannot run asynchronously"))
    (kill-new (org-export-as 'gfm subtreep visible-only body-only))
    (message "GFM export copied to clipboard")))

(use-package ox-html
  :ensure nil
  :after org
  :init
  (defun my/org-export-to-clipboard-as-rich-text ()
    "Export the active Org region or buffer as rich text."
    (interactive)
    (require 'ox-ascii)
    (require 'ox-html)
    (let* ((html (org-export-as 'html nil nil t))
           (plain (org-export-as 'ascii nil nil t))
           (selection (copy-sequence plain)))
      (add-text-properties 0 (length selection)
                           (list 'text/html html)
                           selection)
      (kill-new plain)
      (gui-set-selection 'CLIPBOARD selection)
      (message "Rich-text export copied to clipboard"))))

;;; Evil keybindings
;;;; Leader keymaps
(defvar-keymap my/leader-agents-map
  :doc "Coding agent commands."
  "a" #'agent-shell
  "d" #'agent-shell-attention-dashboard
  "f" #'agent-shell-send-file
  "n" #'agent-shell-new-shell
  "q" #'agent-shell-quote-region
  "s" #'agent-shell-send-dwim
  "t" #'agent-shell-toggle)

(defvar-keymap my/leader-buffers-map
  :doc "Buffer commands."
  "b" #'tabspaces-switch-buffer-and-tab
  "d" #'kill-current-buffer
  "l" #'evil-switch-to-windows-last-buffer
  "n" #'next-buffer
  "p" #'previous-buffer
  "r" #'revert-buffer
  "s" #'write-file
  "S" #'evil-write-all
  "x" #'scratch-buffer)

(defvar-keymap my/leader-code-map
  :doc "Language-server code commands."
  "a" #'eglot-code-actions
  "d" #'xref-find-definitions
  "D" #'eglot-find-declaration
  "f" #'eglot-format
  "h" #'eldoc-doc-buffer
  "I" #'eglot-find-implementation
  "i" #'eglot-hierarchy-call-hierarchy
  "n" #'eglot-rename
  "o" #'my/eglot-hierarchy-outgoing-calls
  "r" #'xref-find-references
  "s" #'consult-imenu
  "S" #'xref-find-apropos
  "t" #'eglot-find-typeDefinition)

(defvar-keymap my/leader-files-map
  :doc "File commands."
  "f" #'find-file
  "r" #'consult-recent-file
  "s" #'write-file
  "y" #'my/copy-file-name
  "Y" #'my/copy-project-relative-file-path)

(defvar-keymap my/leader-windows-map
  :doc "Window commands."
  "s" #'evil-window-split
  "v" #'evil-window-vsplit
  "n" #'evil-window-new
  "p" #'evil-window-mru
  "q" #'evil-quit
  "o" #'delete-other-windows
  "=" #'balance-windows
  "+" #'evil-window-increase-height
  "-" #'evil-window-decrease-height
  "<" #'evil-window-decrease-width
  ">" #'evil-window-increase-width
  "f" #'ffap-other-window
  "T" #'tab-window-detach
  "h" #'evil-window-move-far-left
  "j" #'evil-window-move-very-bottom
  "k" #'evil-window-move-very-top
  "l" #'evil-window-move-far-right)

(defvar-keymap my/leader-git-map
  :doc "Git commands."
  "d" #'my/magit-status-fullframe
  "g" #'magit-status
  "p" #'diff-hl-show-hunk
  "P" #'magit-diff-buffer-file
  "r" #'diff-hl-revert-hunk
  "R" #'vc-revert
  "s" #'diff-hl-stage-current-hunk
  "S" #'magit-file-stage
  "u" #'magit-diff-unstaged)

(defvar-keymap my/leader-help-map
  :doc "Help commands."
  "." #'helpful-at-point
  "a" #'apropos-command
  "b" #'describe-bindings
  "d" #'apropos-documentation
  "f" #'helpful-callable
  "i" #'info
  "k" #'helpful-key
  "m" #'describe-mode
  "o" #'describe-symbol
  "p" #'describe-package
  "r" #'info-emacs-manual
  "u" #'apropos-user-option
  "v" #'helpful-variable
  "w" #'where-is
  "x" #'helpful-command)

(defvar-keymap my/leader-insert-map
  :doc "Insert commands."
  "e" #'emoji-search
  "i" #'yank-media
  "u" #'insert-char)

(defvar-keymap my/leader-notes-map
  :doc "Notes and Org commands."
  "-" #'my/org-browse-notes
  "a" #'org-agenda
  "f" #'my/org-find-file-in-notes
  "l" #'org-store-link
  "m" #'org-tags-view
  "n" #'org-capture
  "N" #'org-capture-goto-last-stored
  "s" #'my/org-search-notes
  "t" #'org-todo-list
  "y" #'my/org-gfm-export-to-clipboard
  "Y" #'my/org-export-to-clipboard-as-rich-text)

(defvar-keymap my/leader-search-map
  :doc "Search and jump commands."
  "b" #'my/search-open-buffers
  "m" #'bookmark-jump
  "s" #'my/search-project-symbol-at-point
  "t" #'consult-ripgrep
  "u" #'vundo)

(defvar-keymap my/leader-tabs-map
  :doc "Tab and workspace commands."
  "." #'tabspaces-switch-or-create-workspace
  "[" #'tab-bar-switch-to-prev-tab
  "]" #'tab-bar-switch-to-next-tab
  "d" #'tabspaces-close-workspace
  "D" #'tabspaces-kill-buffers-close-workspace
  "n" #'tab-bar-new-tab
  "o" #'tab-bar-close-other-tabs
  "p" #'tabspaces-open-or-create-project-and-workspace
  "r" #'tab-bar-rename-tab
  "TAB" #'tab-recent)

(defvar-keymap my/leader-toggle-map
  :doc "Toggle commands."
  "c" #'global-display-fill-column-indicator-mode
  "f" #'flymake-mode
  "F" #'toggle-frame-fullscreen
  "r" #'read-only-mode
  "v" #'visible-mode
  "w" #'visual-line-mode)

(defvar-keymap my/leader-map
  :doc "Global leader keymap."
  "\"" #'evil-show-registers
  "." #'project-find-file
  "*" #'my/search-symbol-at-point
  "/" #'consult-line
  "," #'tabspaces-switch-to-buffer
  "'" #'evil-show-marks
  "`" #'evil-switch-to-windows-last-buffer
  ":" #'execute-extended-command
  ";" #'pp-eval-expression
  "O" #'my/evil-open-line-above-and-stay-normal
  "j" #'evil-show-jumps
  "o" #'my/evil-open-line-below-and-stay-normal
  "u" #'universal-argument
  "y" #'my/copy-with-context
  "w" my/leader-windows-map
  "a" my/leader-agents-map
  "b" my/leader-buffers-map
  "c" my/leader-code-map
  "f" my/leader-files-map
  "g" my/leader-git-map
  "h" my/leader-help-map
  "i" my/leader-insert-map
  "n" my/leader-notes-map
  "s" my/leader-search-map
  "TAB" my/leader-tabs-map
  "t" my/leader-toggle-map)

(which-key-add-keymap-based-replacements
  my/leader-map
  "a" (cons "agents" my/leader-agents-map)
  "b" (cons "buffers" my/leader-buffers-map)
  "c" (cons "code" my/leader-code-map)
  "f" (cons "files" my/leader-files-map)
  "g" (cons "git" my/leader-git-map)
  "h" (cons "help" my/leader-help-map)
  "i" (cons "insert" my/leader-insert-map)
  "n" (cons "notes" my/leader-notes-map)
  "s" (cons "search" my/leader-search-map)
  "TAB" (cons "tabs" my/leader-tabs-map)
  "t" (cons "toggle" my/leader-toggle-map)
  "w" (cons "windows" my/leader-windows-map))

;;;; Non-leader bindings
(with-eval-after-load 'evil
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "j" #'evil-next-visual-line)
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "k" #'evil-previous-visual-line)
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "<down>" #'evil-next-visual-line)
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "<up>" #'evil-previous-visual-line)
  (keymap-set evil-insert-state-map "<down>" #'evil-next-visual-line)
  (keymap-set evil-insert-state-map "<up>" #'evil-previous-visual-line)
  (keymap-set evil-normal-state-map "0" #'my/evil-smart-beginning-of-line)
  (keymap-set evil-normal-state-map "Y" #'evil-yank-line)
  (keymap-set evil-visual-state-map "Y" #'evil-yank)
  (keymap-set evil-normal-state-map "C-a" #'mark-whole-buffer)
  (keymap-set evil-insert-state-map "C-a" #'mark-whole-buffer)
  (keymap-set evil-visual-state-map "C-c" #'clipboard-kill-ring-save)
  (keymap-set evil-visual-state-map "C-<insert>" #'clipboard-kill-ring-save)
  (keymap-set evil-insert-state-map "C-v" #'clipboard-yank)
  (keymap-set evil-visual-state-map "C-v" #'evil-visual-paste)
  (keymap-set evil-insert-state-map "S-<insert>" #'clipboard-yank)
  (keymap-unset evil-normal-state-map "C-x" t)
  (keymap-unset evil-insert-state-map "C-x" t)
  (keymap-set evil-visual-state-map "C-x" #'clipboard-kill-region)
  (keymap-set evil-normal-state-map "S-<delete>" #'evil-delete-line)
  (keymap-set evil-visual-state-map "S-<delete>" #'clipboard-kill-region)
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "C-s" #'save-buffer)
  (keymap-set evil-insert-state-map "C-s" #'my/evil-normal-state-and-save)
  (evil-ex-define-cmd "q[uit]" #'evil-delete-buffer)
  (evil-ex-define-cmd "qa[ll]" #'evil-quit-all)
  (keymap-set evil-visual-state-map "<backspace>" #'evil-delete)
  (keymap-set evil-insert-state-map "C-h" #'evil-delete-backward-word)
  (keymap-set evil-motion-state-map "C-<i>" #'evil-jump-forward)
  (keymap-set evil-normal-state-map "C-j" #'evil-window-down)
  (keymap-set evil-normal-state-map "C-k" #'evil-window-up)
  (keymap-set evil-normal-state-map "C-h" #'evil-window-left)
  (keymap-set evil-normal-state-map "C-l" #'evil-window-right)
  (keymap-set evil-normal-state-map "C-d" #'my/evil-scroll-down-and-center)
  (keymap-set evil-normal-state-map "C-u" #'my/evil-scroll-up-and-center)
  (keymap-set evil-normal-state-map "n" #'my/evil-search-next-and-center)
  (keymap-set evil-normal-state-map "N" #'my/evil-search-previous-and-center)
  (keymap-set evil-normal-state-map "{" #'my/evil-backward-paragraph-and-center)
  (keymap-set evil-normal-state-map "}" #'my/evil-forward-paragraph-and-center)
  (keymap-set evil-normal-state-map "[ c" #'my/diff-hl-previous-hunk-and-center)
  (keymap-set evil-normal-state-map "] c" #'my/diff-hl-next-hunk-and-center)
  (keymap-set evil-normal-state-map "[ d" #'my/flymake-goto-prev-error-and-center)
  (keymap-set evil-normal-state-map "] d" #'my/flymake-goto-next-error-and-center)
  (keymap-set evil-normal-state-map "-" #'dired-jump))

(with-eval-after-load 'evil
  (keymap-set evil-normal-state-map "g d" #'xref-find-definitions)
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map)
   "g r a" #'eglot-code-actions)
  (keymap-set evil-normal-state-map "g r i" #'eglot-find-implementation)
  (keymap-set evil-normal-state-map "g r n" #'eglot-rename)
  (keymap-set evil-normal-state-map "g r r" #'xref-find-references)
  (keymap-set evil-normal-state-map "g r t" #'eglot-find-typeDefinition)
  (keymap-set evil-normal-state-map "g O" #'consult-imenu)
  (keymap-set evil-normal-state-map "K" #'eldoc-doc-buffer)
  (keymap-set evil-insert-state-map "C-k" #'eldoc))

;;;; Leader binding
(with-eval-after-load 'evil
  (my/keymap-set-many
   (list evil-normal-state-map evil-visual-state-map evil-motion-state-map)
   "SPC" my/leader-map))

(with-eval-after-load 'org-agenda
  (with-eval-after-load 'evil
    (evil-define-key 'normal org-agenda-mode-map
      (kbd "SPC") my/leader-map)))

;; Magit binds SPC to scrolling in keymaps that hide the global leader.
(with-eval-after-load 'magit
  (with-eval-after-load 'evil
    (dolist (map (list magit-mode-map magit-diff-mode-map))
      (evil-define-key* '(normal visual) map (kbd "SPC") my/leader-map))))

(with-eval-after-load 'git-rebase
  (with-eval-after-load 'evil
    (evil-define-key '(normal visual) git-rebase-mode-map
      (kbd "SPC") my/leader-map)))

;;; Machine-specific configuration
;; Loaded last so it can override anything above. This file is intentionally
;; NOT synced between machines.
(let ((local-file (expand-file-name "machine-specific.el" user-emacs-directory)))
  (when (file-exists-p local-file)
    (load local-file nil t)))

;; Allow emacsclients to connect. This enables
;; - AI inspection using safe wrappers
;; - em, emg, and the desktop entry to open frames on the running server
;; Those launchers start a daemon when no server is running, and a daemon
;; starts its own server; this `server-start' covers Emacs run without
;; --daemon. Started last so a client can never get a frame before the theme
;; (and any machine-specific overrides above) have finished loading.
(use-package server
  :ensure nil
  :custom
  ;; Stop the daemon when its last client frame closes, after offering to
  ;; save modified buffers.  Only affects daemons.
  (server-stop-automatically 'delete-frame)
  :config
  (unless (server-running-p)
    (server-start)))
