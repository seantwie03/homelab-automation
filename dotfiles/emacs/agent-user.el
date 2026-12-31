;;; agent-user.el --- Run coding agents as the agent user -*- lexical-binding: t; -*-

;; Symlinked into `user-emacs-directory' by the `agent_user' Ansible role.
;; Adds isolated `dev-bot' entries to `agent-shell' while leaving the default
;; agents running as the current user.  See roles/system/agent_user/README.md.

(require 'cl-lib)
(require 'map)

(declare-function acp-make-error "acp")
(declare-function acp-send-response "acp")
(declare-function agent-shell-anthropic-make-claude-code-config "agent-shell-anthropic")
(declare-function agent-shell-antigravity-make-agent-config "agent-shell-antigravity")
(declare-function agent-shell-default-agent-config-makers "agent-shell")
(declare-function agent-shell-get-config "agent-shell")

(defvar my--agent-shell-agent-user-agents
  '(antigravity-dev-bot claude-code-dev-bot)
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

(defun my/agent-shell-antigravity-dev-bot-config ()
  "Return an Antigravity config that runs as the agent user in auto mode."
  (let ((config (copy-alist (agent-shell-antigravity-make-agent-config))))
    (setf (map-elt config :identifier) 'antigravity-dev-bot
          (map-elt config :mode-line-name) "Antigravity (dev-bot)"
          (map-elt config :buffer-name) "Antigravity (dev-bot)"
          (map-elt config :default-config-options) (lambda () '(("mode" . "auto"))))
    config))

(defun my/agent-shell-claude-code-dev-bot-config ()
  "Return a Claude Code config that runs as the agent user in auto mode."
  (let ((config (copy-alist (agent-shell-anthropic-make-claude-code-config))))
    (setf (map-elt config :identifier) 'claude-code-dev-bot
          (map-elt config :mode-line-name) "Claude (dev-bot)"
          (map-elt config :buffer-name) "Claude (dev-bot)"
          (map-elt config :default-session-mode-id) (lambda () "auto"))
    config))

(defun my/agent-shell-agent-configs ()
  "Return agent config makers with the agent-user entries listed first."
  (append (list #'my/agent-shell-antigravity-dev-bot-config
                #'my/agent-shell-claude-code-dev-bot-config)
          (agent-shell-default-agent-config-makers)))

;; Configured at top level rather than inside `with-eval-after-load' so
;; `machine-specific.el' keeps the final word even though `agent-shell' loads
;; after startup.
(setq agent-shell-command-prefix #'my/agent-shell-command-prefix)
(add-hook 'agent-shell-outgoing-request-decorator-functions
          #'my/agent-shell-hide-file-access)
(advice-add 'agent-shell--on-request
            :before-until #'my/agent-shell-refuse-access)
;; Set last so the dev-bot entries are not exposed if anything above fails.
(setq agent-shell-agent-configs #'my/agent-shell-agent-configs)

;;; agent-user.el ends here
