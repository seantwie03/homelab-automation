#!/bin/bash
# Checks what the agent user can and cannot do, by running commands through
# agent-run as an agent would. Run it as the user who starts agents, not as
# root. It works in temporary directories, which it removes.
#
# The single-quoted commands are expanded by the shell that runs them.
# shellcheck disable=SC2016

if [ "$(id -u)" -eq 0 ]; then
    echo "run this as the user who starts agents, not as root" >&2
    exit 1
fi

code_dir=/srv/s
org_dir=/srv/u
failures=0

pass() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }

# expect_ok NAME COMMAND...    expect_refused NAME COMMAND...
expect_ok() {
    local name="$1" output
    shift
    if output=$("$@" 2>&1); then pass "$name"; else fail "$name: ${output:0:200}"; fi
}
expect_refused() {
    local name="$1"
    shift
    if "$@" >/dev/null 2>&1; then fail "$name"; else pass "$name"; fi
}

agent() { (cd "$work" && agent-run bash -c "$1"); }
me() { (cd "$work" && bash -c "$1"); }

work=$(mktemp -d "$code_dir/check-agent-user.XXXXXX") || exit 1
org_work=$(mktemp -d "$org_dir/check-agent-user.XXXXXX") || exit 1
secret=$(mktemp "$HOME/check-agent-user.XXXXXX") || exit 1
trap 'rm -rf "$work" "$org_work" "$secret"' EXIT
echo secret >"$secret"
# mktemp makes private directories, which would hide the inherited ACL.
chmod 770 "$work" "$org_work"

echo "== Identity"
agent_name=$(agent 'id -un')
if [ -n "$agent_name" ] && [ "$agent_name" != "$(id -un)" ]; then
    pass "commands run as $agent_name"
else
    fail "commands run as '$agent_name'"
    exit 1
fi
expect_ok "HOME is the agent's own" agent "[ \"\$HOME\" = /home/$agent_name ] && touch ~/.check && rm ~/.check"
expect_ok "it starts in the current directory" agent "[ \"\$PWD\" = '$work' ]"
expect_ok "it is in no other group" [ "$(id -Gn "$agent_name")" = "$agent_name" ]
# Its systemd manager keeps the groups that it started with.
expect_ok "running agents are in no other group" agent '[ "$(id -Gn)" = "$(id -un)" ]'

echo "== Isolation"
expect_refused "cannot list $HOME" agent "ls '$HOME'"
expect_refused "cannot read a file in $HOME" agent "cat '$secret'"
expect_refused "cannot write in $HOME" agent "touch '$HOME/check-agent-user'"
expect_refused "cannot use sudo" agent 'sudo -n true'
expect_refused "cannot reach the user's runtime directory" agent "ls /run/user/$(id -u)"
expect_refused "cannot signal the user's processes" agent "kill -0 $$"
expect_refused "cannot manage the system's libvirt" agent 'virsh -c qemu:///system list'
expect_refused "cannot enter /srv/nfs" agent 'ls /srv/nfs'
if [ -S /tmp/.X11-unix/X0 ]; then
    # The server's first byte is 1 if it accepts a client that has no key.
    expect_refused "cannot use the user's X11 display" agent "python3 -c '
import socket, struct
s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(\"/tmp/.X11-unix/X0\")
s.send(struct.pack(\"<BxHHHHxx\", 0x6c, 11, 0, 0, 0)); raise SystemExit(s.recv(1) != b\"\\x01\")'"
else
    echo "skip  no X11 display to try"
fi

cd "$HOME" || exit 1
message=$(agent-run true 2>&1)
if [ "$?" -eq 1 ] && [[ "$message" == *"cannot enter $HOME"* ]]; then
    pass "agent-run explains a directory it cannot enter"
else
    fail "agent-run in $HOME: $message"
fi

echo "== Shared files"
expect_ok "user creates a file and a directory" me 'echo one >mine.txt; mkdir mydir; echo one >mydir/f'
expect_ok "agent edits, adds, and deletes the user's files" agent 'echo two >>mine.txt && echo two >mydir/new && rm mydir/f'
# Many tools, Claude Code among them, write a new file and rename it.
expect_ok "agent replaces a file" agent 'echo new >.tmp.$$ && mv .tmp.$$ mine.txt'
expect_ok "agent creates a file and a directory" agent 'echo one >its.txt; mkdir itsdir; echo one >itsdir/f'
expect_ok "user edits, adds, and deletes the agent's files" me 'echo two >>mine.txt && echo two >>its.txt && echo two >itsdir/new && rm itsdir/f'
expect_refused "other users are kept out" me '[ "$(stat -c %a its.txt | tail -c 2)" != 0 ]'
both_edit_org() {
    cd "$org_work" && echo one >inbox.org &&
        agent-run bash -c 'echo two >>inbox.org && echo one >note.org' &&
        echo two >>note.org
}
expect_ok "both edit files in $org_dir" both_edit_org

echo "== Git"
git_id='git config user.name check; git config user.email check@example.invalid'
expect_ok "user creates a repository" me "git init -q repo && cd repo && $git_id && echo a >a && git add . && git commit -qm 1"
expect_ok "agent edits, commits, and packs it" agent 'cd repo && echo b >>a && echo c >c && git add . && git commit -qm 2 && git gc -q'
expect_ok "user commits after the agent" me 'cd repo && echo d >>c && git commit -qam 3 && git switch -qc topic && git gc -q'
expect_ok "agent stashes, rebases, and switches" agent 'cd repo && echo e >>c && git stash -q && git stash pop -q && git commit -qam 4 && git rebase -q @~2 && git switch -q -'
expect_ok "agent clones it" agent "git clone -q repo clone && cd clone && $git_id && echo f >f && git add . && git commit -qm 5"
expect_ok "user commits in the agent's clone" me 'cd clone && echo g >>f && git commit -qam 6 && git gc -q'

echo "== Stopping"
# One child stays in the agent's process group, one leaves it, and the agent
# itself ignores SIGTERM.
marker="98$$"
(cd "$work" && exec setsid agent-run bash -c "trap '' TERM; sleep $marker.1 & setsid sleep $marker.2 & sleep $marker.3 && sleep $marker.4") >/dev/null 2>&1 &
for _ in {1..50}; do
    [ "$(pgrep -u "$agent_name" -fc "^sleep $marker")" -eq 3 ] && break
    sleep 0.1
done
if [ "$(pgrep -u "$agent_name" -fc "^sleep $marker")" -eq 3 ]; then
    agent_uid=$(id -u "$agent_name")
    dumps_before=$(find /var/lib/systemd/coredump -name "core.*.$agent_uid.*" 2>/dev/null | wc -l)
    kill -TERM "$!"
    for _ in {1..80}; do
        pgrep -u "$agent_name" -f "sleep $marker" >/dev/null || break
        sleep 0.1
    done
    expect_refused "stopping agent-run stops everything it started" pgrep -u "$agent_name" -f "sleep $marker"
    sleep 1
    dumps_after=$(find /var/lib/systemd/coredump -name "core.*.$agent_uid.*" 2>/dev/null | wc -l)
    expect_ok "stopping it writes no core dump" [ "$dumps_after" -le "$dumps_before" ]
else
    fail "the processes to stop did not start"
fi
# After a failure, do not leave them behind.
agent "pkill -KILL -f '^sleep $marker'" >/dev/null 2>&1

echo
if [ "$failures" -eq 0 ]; then echo "All checks passed."; else echo "$failures checks failed."; fi
[ "$failures" -eq 0 ]
