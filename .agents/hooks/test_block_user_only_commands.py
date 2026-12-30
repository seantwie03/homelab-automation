"""Run with: python3 -m unittest discover .agents/hooks"""

import json
import subprocess
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("block_user_only_commands.py")


def run_hook(stdin: str) -> str:
    result = subprocess.run([HOOK], input=stdin, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)["decision"]


def decision(command: str) -> str:
    return run_hook(json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": command}}}))


class HookTest(unittest.TestCase):
    def test_denied(self) -> None:
        for command in [
            "git commit -m x",
            "git -C /opt/homelab-automation push",
            "git -c user.name=x commit",
            "/usr/bin/git add .",
            "git restore --staged README.md",
            "git status && git push",
            "git status\ngit push",
            "if true; then git commit; fi",
            "GIT_DIR=x git add .",
            "timeout 5 git push",
            "bash -c 'git commit -m x'",
            'echo "$(git commit -m x)"',
            "h t",
            "/usr/local/bin/h commit",
            "sudo ansible-pull desktop22.yml",
            "sudo -n true",
            "ansible-playbook --check desktop22.yml",
            "ansible localhost -m ping",
            "systemctl start ansible-pull.service",
            "gh pr merge 1",
        ]:
            with self.subTest(command):
                self.assertEqual(decision(command), "deny")

    def test_allowed(self) -> None:
        for command in [
            "",
            "git status",
            "git diff --cached",
            "git log --grep commit",
            "rg 'git commit' docs",
            "ansible-lint",
            "ansible-doc ansible.builtin.copy",
            "h logs",
            "h k ps",
            "systemctl status ansible-pull.service",
            "vms/vm-test.py apply --check-idempotence desktop25-kde-vm",
            "ssh root@desktop25-kde-vm 'ansible-playbook site.yml'",
            "cat <<EOF\nit's fine\nEOF",
        ]:
            with self.subTest(command):
                self.assertEqual(decision(command), "allow")

    def test_asks(self) -> None:
        self.assertEqual(decision("gh api user"), "force_ask")

    def test_terminal_input_is_checked(self) -> None:
        payload = {
            "toolCall": {"name": "manage_task", "args": {"Action": "send_input", "Input": "git push\n"}}
        }
        self.assertEqual(run_hook(json.dumps(payload)), "deny")

    def test_errors_are_denied(self) -> None:
        for stdin in ["", "[]", "{}"]:
            with self.subTest(stdin):
                self.assertEqual(run_hook(stdin), "deny")


if __name__ == "__main__":
    unittest.main()
