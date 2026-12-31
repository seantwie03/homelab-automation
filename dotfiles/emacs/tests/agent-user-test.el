;;; agent-user-test.el --- Tests for agent-user.el -*- lexical-binding: t; -*-

(require 'ert)
(require 'cl-lib)
(require 'map)

;; These tests go through agent-shell's own functions and resolved configs,
;; so that they fail if an update to agent-shell or a mismatch between config
;; identifiers and the isolation list removes the protection.

(defun my--agent-user-resolved-config (identifier)
  "Return the resolved `agent-shell' config with IDENTIFIER."
  (or (seq-find (lambda (config)
                  (eq (map-elt config :identifier) identifier))
                (agent-shell--resolved-agent-configs))
      (ert-fail (format "No agent-shell config for %S" identifier))))

(defun my--agent-user-make-real-client (config)
  "Return the ACP client produced by CONFIG's `:client-maker' in the current buffer."
  (setq-local agent-shell--state (list (cons :agent-config config)))
  (funcall (map-elt config :client-maker) (current-buffer)))

(defun my--agent-user-test-request (config method params)
  "Return the responses to a METHOD request with PARAMS for agent CONFIG."
  (let (responses)
    (cl-letf (((symbol-function 'acp-send-response)
               (cl-function (lambda (&key _client response)
                              (push response responses))))
              ((symbol-function 'agent-shell--update-fragment) #'ignore))
      (agent-shell--on-request
       :state (list (cons :agent-config config)
                    (cons :client '((:process)))
                    (cons :active-requests nil)
                    (cons :last-entry-type nil))
       :acp-request `((id . 7) (method . ,method) (params . ,params))))
    responses))

(ert-deftest my/agent-shell-dev-bot-configs-are-listed-first-in-auto-mode ()
  (require 'agent-shell)
  (let* ((configs (agent-shell--resolved-agent-configs))
         (first (nth 0 configs))
         (second (nth 1 configs)))
    (should (eq (map-elt first :identifier) 'antigravity-dev-bot))
    (should (equal (map-elt first :mode-line-name) "Antigravity (dev-bot)"))
    (should (equal (agent-shell--format-buffer-name
                    (map-elt first :buffer-name) "proj")
                   "Antigravity (dev-bot) @ proj"))
    (should (equal (funcall (map-elt first :default-config-options))
                   '(("mode" . "auto"))))
    (should (eq (map-elt second :identifier) 'claude-code-dev-bot))
    (should (equal (map-elt second :mode-line-name) "Claude (dev-bot)"))
    (should (equal (agent-shell--format-buffer-name
                    (map-elt second :buffer-name) "proj")
                   "Claude (dev-bot) @ proj"))
    (should (equal (funcall (map-elt second :default-session-mode-id))
                   "auto"))))

(ert-deftest my/agent-shell-runs-only-dev-bot-agents-as-the-agent-user ()
  (require 'agent-shell)
  (dolist (case '((antigravity-dev-bot . ("agent-run" "agy" "acp"))
                  (claude-code-dev-bot . ("agent-run" "claude-agent-acp"))
                  (antigravity . ("agy" "acp"))
                  (claude-code . ("claude-agent-acp"))
                  (kiro . ("kiro-cli" "acp"))))
    (let ((config (my--agent-user-resolved-config (car case))))
      (with-temp-buffer
        (let ((client (my--agent-user-make-real-client config)))
          (should (equal (cons (map-elt client :command)
                               (map-elt client :command-params))
                         (cdr case))))))))

(ert-deftest my/agent-shell-offers-file-access-only-to-non-dev-bot-agents ()
  (require 'agent-shell)
  (dolist (case '((antigravity-dev-bot . :false)
                  (claude-code-dev-bot . :false)
                  (antigravity . t)
                  (claude-code . t)
                  (kiro . t)))
    (let ((config (my--agent-user-resolved-config (car case))))
      (with-temp-buffer
        (my--agent-user-make-real-client config)
        (let* ((request (acp-make-initialize-request
                         :protocol-version 1
                         :read-text-file-capability t
                         :write-text-file-capability t))
               (sent (agent-shell--decorate-outgoing-request
                      :shell-buffer (current-buffer) :acp-request request))
               (fs (map-nested-elt sent '(:params clientCapabilities fs))))
          (should (eq (map-elt fs 'readTextFile) (cdr case)))
          (should (eq (map-elt fs 'writeTextFile) (cdr case)))
          (should (equal (map-nested-elt sent '(:params protocolVersion)) 1)))))))

(ert-deftest my/agent-shell-refuses-requests-from-the-agent-user ()
  (require 'agent-shell)
  (let* ((dir (make-temp-file "agent-shell-access-" t))
         (secret (expand-file-name "secret" dir))
         (new (expand-file-name "new" dir)))
    (unwind-protect
        (progn
          (write-region "secret" nil secret nil 'silent)
          (dolist (identifier '(antigravity-dev-bot claude-code-dev-bot))
            (let ((config (my--agent-user-resolved-config identifier)))
              (dolist (request `(("fs/read_text_file" (path . ,secret))
                                 ("fs/write_text_file" (path . ,new) (content . "x"))
                                 ("terminal/create" (command . "true"))))
                (let ((responses (my--agent-user-test-request
                                  config (car request) (cdr request))))
                  (should (= (length responses) 1))
                  (should (equal (map-elt (car responses) :request-id) 7))
                  (should (map-elt (car responses) :error))
                  (should-not (map-elt (car responses) :result))))))
          (should-not (file-exists-p new)))
      (delete-directory dir t))))

(ert-deftest my/agent-shell-reads-files-for-non-dev-bot-agents ()
  (require 'agent-shell)
  (let ((file (make-temp-file "agent-shell-access-" nil nil "text")))
    (unwind-protect
        (dolist (identifier '(antigravity claude-code kiro))
          (let ((config (my--agent-user-resolved-config identifier)))
            (should (equal (map-nested-elt
                            (car (my--agent-user-test-request
                                  config "fs/read_text_file" `((path . ,file))))
                            '(:result content))
                           "text"))))
      (delete-file file))))

(ert-deftest my/agent-shell-agent-user-configures-at-top-level ()
  (dlet ((agent-shell-agent-configs nil)
         (agent-shell-command-prefix nil)
         (agent-shell-outgoing-request-decorator-functions nil)
         (after-load-alist nil))
    (load (expand-file-name "agent-user.el" user-emacs-directory) nil t)
    (should (eq (symbol-value 'agent-shell-command-prefix)
                #'my/agent-shell-command-prefix))
    (should (eq (symbol-value 'agent-shell-agent-configs)
                #'my/agent-shell-agent-configs))
    (should (memq #'my/agent-shell-hide-file-access
                  (symbol-value 'agent-shell-outgoing-request-decorator-functions)))
    (should-not after-load-alist)))

;;; agent-user-test.el ends here
