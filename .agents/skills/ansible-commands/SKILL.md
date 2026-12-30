---
name: ansible-commands
description: Use when running Ansible commands in this homelab repository, especially ansible-doc or ansible-lint validation, or when tempted to run a playbook, which agents do only in a VM. Prefer host-visible execution when sandboxing can hide installed collections, inventory behavior, system facts, or Ansible temporary-file behavior.
---

# Ansible Commands

This repository is validated against the real workstation environment. A
read-only sandbox can block Ansible temporary files, installed collection
discovery, local inventory behavior, or access to host state.

Run `ansible-doc` and `ansible-lint` with full host access rather than a sandboxed shell; ask the user for approval to escalate if your environment blocks it by default.

Never run `ansible-playbook`, `ansible-pull`, or an ad-hoc `ansible` command on a real host, even with permission or in check mode. The ground rules in `AGENTS.md` reserve that for the user, and every agent's settings block it. To run a playbook, use a VM: `vms/vm-test.py apply` (see `vms/README.md`).

Use the narrowest useful command:

- use `ansible-doc <module_or_plugin>` to verify module arguments and behavior
- use `ansible-lint <playbook>.yml` for syntax validation; it includes Ansible's own syntax check
- use `ansible-lint` for repository linting
- use `.agents/skills/check-homelab-host/scripts/list-roles.sh <playbook>.yml` to list a playbook's roles

When an Ansible command fails, report whether it failed because of syntax,
missing collections, inventory or host targeting, permissions, or sandboxing. If
a sandboxed run failed with a likely sandbox-related temp-directory or
host-access error, rerun the same command outside the sandbox before treating
the failure as a repository defect.
