"""Whether Emacs works with the user's configuration."""

import shlex

from capabilities import run

# Runs after the configuration, in a daemon of its own. It leaves without the hooks
# that save history, which would overwrite that of the Emacs that the user has open.
# It removes the warnings about missing parsers while there are none at all: Neovim
# installs them for both editors when the user first opens it.
REPORT = r"""
(defun capability-test-warnings ()
    (when (get-buffer "*Warnings*")
        (with-current-buffer "*Warnings*"
            (unless (file-expand-wildcards (concat (car treesit-extra-load-path) "/*.so"))
                (let ((inhibit-read-only t))
                    (flush-lines "Warning (treesit): Cannot activate" (point-min) (point-max))))
            (string-trim (buffer-string)))))
(defun capability-test-report ()
    (let ((warnings (or (capability-test-warnings) "")))
        (princ (concat warnings "\n") #'external-debugging-output)
        (setq kill-emacs-hook nil)
        (ignore-errors (server-force-delete))
        (kill-emacs (if (string-empty-p warnings) 0 1))))
(add-hook 'emacs-startup-hook #'capability-test-report 100)
"""


def test_emacs_starts_without_warnings() -> None:
    # On a new host, the first start installs all packages.
    run(f"emacs --fg-daemon=capability-test --eval {shlex.quote(f'(progn {REPORT})')}", timeout=600)
