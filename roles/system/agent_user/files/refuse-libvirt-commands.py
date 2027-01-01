#!/usr/bin/python3
"""Refuses virsh commands that libvirt's hook cannot check.

Claude Code and Antigravity run this before each shell command, with the tool
call as JSON on standard input. It matches the command's text, so it stops a
confused agent, but not a script that runs the same command.
"""

import json
import re
import sys

REFUSED = (
    "attach-device",
    "attach-disk",
    "change-media",
    "qemu-monitor-command",
    "update-device",
)

# virsh where a command can start, its options, and then its own command. So
# this ignores text that only mentions one, and a command for virsh in a VM,
# such as ssh VM 'virsh attach-disk x'.
VIRSH = re.compile(
    r"""(?:^|[;&|(`\n])\s*
    (?:(?:\w+=\S*|do|then|else|if|while|!|sudo|env|command|exec|time|timeout\s+\S+)\s+)*
    (?:/usr)?(?:/bin/)?virsh\s+
    (?:(?:-[cdeklK]|--(?:connect|debug|escape|keepalive-interval|keepalive-count|log))\s+\S+\s+|-\S+\s+)*
    ([a-z-]+)""",
    re.VERBOSE,
)


def refusal(command: str) -> str | None:
    """Returns why COMMAND is refused, or None."""
    for name in VIRSH.findall(command.replace("\\\n", " ")):
        if name in REFUSED:
            return (
                f"virsh {name} is refused, since it changes a running VM past libvirt's hook. Do not look for another way: "
                "tell the user which command you wanted to run and why."
            )
    return None


def main() -> None:
    call = json.load(sys.stdin)
    if "toolCall" in call:
        # Antigravity, which expects an answer. {} leaves its own checks in place.
        reason = refusal(call["toolCall"].get("args", {}).get("CommandLine", ""))
        print(json.dumps({"decision": "deny", "reason": reason} if reason else {}))
    elif reason := refusal(call.get("tool_input", {}).get("command", "")):
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        print(json.dumps({"hookSpecificOutput": decision}))


if __name__ == "__main__":
    main()
