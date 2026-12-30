#!/usr/bin/env python3
"""Antigravity PreToolUse hook that enforces the ground rules in AGENTS.md.

Antigravity has no permission rules per project, so this hook applies the
"deny" and "ask" Bash rules of .claude/settings.json to its shell commands.

Antigravity ignores a hook that fails, and runs the command. Every error here
is therefore turned into a refusal.
"""

import json
import re
import shlex
import sys
from pathlib import Path

SETTINGS = Path(__file__).resolve().parents[2] / ".claude/settings.json"
SEPARATORS = ";&|()<>`\n"
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
SHELL_WORDS = {"!", "{", "do", "elif", "else", "if", "then", "until", "while"}
WRAPPERS = {"command", "env", "exec", "nice", "nohup", "setsid", "time", "timeout", "xargs"}
SHELLS = {"bash", "dash", "sh", "zsh"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--namespace", "--work-tree"}


def load_rules(decision: str) -> list[list[str]]:
    """Return the words that each Bash rule of this kind starts with."""
    rules = json.loads(SETTINGS.read_text())["permissions"][decision]
    prefixes = [
        rule.removeprefix("Bash(").removesuffix(")").removesuffix(":*").split()
        for rule in rules
        if rule.startswith("Bash(")
    ]
    # simplify() removes options such as "git -C DIR", so rules with a wildcard
    # in the middle have nothing left to match.
    return [prefix for prefix in prefixes if "*" not in prefix]


def split_commands(text: str) -> list[list[str]]:
    """Split a shell command line into the words of each simple command."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:
        # Unbalanced quotes, such as an apostrophe in a here-document.
        return [part.split() for part in re.split(f"[{re.escape(SEPARATORS)}]", text)]

    commands: list[list[str]] = [[]]
    for word in words:
        if word and set(word) <= set(SEPARATORS):
            commands.append([])
        else:
            commands[-1].append(word)
    return commands


def simplify(words: list[str]) -> list[str]:
    """Drop whatever precedes the command itself, and Git's global options."""
    words = list(words)
    wrapped = False
    while words:
        word = words[0]
        name = word.rsplit("/", 1)[-1]
        if name in WRAPPERS:
            wrapped = True
        elif not (
            word in SHELL_WORDS
            or ASSIGNMENT.match(word)
            or (wrapped and (word.startswith("-") or word[0:1].isdigit()))
        ):
            words[0] = name
            break
        words.pop(0)

    if words[:1] == ["git"]:
        while len(words) > 1 and words[1].startswith("-"):
            del words[1 : 3 if words[1] in GIT_OPTIONS_WITH_VALUE else 2]
    return words


def find_match(text: str, prefixes: list[list[str]], depth: int = 0) -> str | None:
    """Return the first rule that a command in this command line matches."""
    if depth > 5:
        raise ValueError("commands are nested too deeply to check")
    for raw_words in split_commands(text):
        words = simplify(raw_words)
        for prefix in prefixes:
            if words[: len(prefix)] == prefix:
                return " ".join(prefix)

        nested = [a or b for word in raw_words for a, b in SUBSTITUTION.findall(word)]
        if words and words[0] in SHELLS | {"eval"}:
            nested += words[1:]
        for inner in nested:
            if match := find_match(inner, prefixes, depth + 1):
                return match
    return None


def decide(payload: dict) -> dict:
    args = payload["toolCall"]["args"]
    text = args.get("CommandLine") or args.get("Input") or ""
    if match := find_match(text, load_rules("deny")):
        return {
            "decision": "deny",
            "reason": f"'{match}' is reserved for the user by the ground rules in AGENTS.md. "
            "Do not look for another way to run it. Tell the user what you wanted to do.",
        }
    if match := find_match(text, load_rules("ask")):
        return {"decision": "force_ask", "reason": f"'{match}' needs the user's approval."}
    return {"decision": "allow"}


def main() -> None:
    try:
        result = decide(json.load(sys.stdin))
    except Exception as error:  # noqa: BLE001
        result = {"decision": "deny", "reason": f"The ground rules hook failed: {error!r}"}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
