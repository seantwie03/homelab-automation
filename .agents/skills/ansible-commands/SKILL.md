---
name: ansible-commands
description: Use when running Ansible commands in this homelab repository, especially ansible, ansible-doc, ansible-playbook syntax checks, or ansible-lint validation. Prefer host-visible execution when sandboxing can hide installed collections, inventory behavior, system facts, or Ansible temporary-file behavior.
---

# Ansible Commands

This repository is validated against the real workstation environment. A
read-only sandbox can block Ansible temporary files, installed collection
discovery, local inventory behavior, or access to host state.

Run these with full host access rather than a sandboxed shell; ask the user
for approval to escalate if your environment blocks it by default:

- `ansible-doc ...`
- `ansible-playbook --syntax-check ...`

Never run a playbook on a real host, not even to validate a change. Apply it in a VM, as the ground rules in `AGENTS.md` say.

Use the narrowest useful command:

- use `ansible-doc <module_or_plugin>` to verify module arguments and behavior
- use `mise run ansible:check` to lint the repository and check every playbook's syntax; `mise.toml` has the separate tasks
- use `ansible-playbook --syntax-check <playbook>.yml` for one playbook

When an Ansible command fails, report whether it failed because of syntax,
missing collections, inventory or host targeting, permissions, or sandboxing. If
a sandboxed run failed with a likely sandbox-related temp-directory or
host-access error, rerun the same command outside the sandbox before treating
the failure as a repository defect.
