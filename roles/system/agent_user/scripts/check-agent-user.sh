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
homelab_repo=/opt/homelab-automation
failures=0

pass() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }
warn() { echo "WARN  $1"; }

# expect_ok NAME COMMAND...    expect_refused NAME REASON COMMAND...
# REASON is a regular expression for the expected error, so that a command that
# fails for another reason, such as a missing program, does not pass.
expect_ok() {
    local name="$1" output
    shift
    if output=$("$@" 2>&1); then pass "$name"; else fail "$name: ${output:0:200}"; fi
}
expect_refused() {
    local name="$1" reason="$2" output
    shift 2
    if output=$("$@" 2>&1); then
        fail "$name"
    elif [[ "$output" =~ $reason ]]; then
        pass "$name"
    else
        fail "$name: failed for another reason: ${output:0:200}"
    fi
}
denied='Permission denied'
# pgrep exits with 1 if it finds nothing, and with more after an error.
none_running() { pgrep -u "$agent_name" -f "$1"; [ "$?" -eq 1 ]; }

agent() { (cd "$work" && agent-run bash -c "$1"); }
agent_in_repo() { (cd "$work/repo" && agent-run bash -c "$1"); }
agent_in_sub() { (cd "$work/repo2/sub" && agent-run bash -c "$1"); }
me() { (cd "$work" && bash -c "$1"); }
both_edit_repo() {
    agent "echo one >'$repo_file'" && echo two >>"$repo_file" && agent "echo three >>'$repo_file'"
}

repo_file=
work=$(mktemp -d "$code_dir/check-agent-user.XXXXXX") || exit 1
org_work=$(mktemp -d "$org_dir/check-agent-user.XXXXXX") || exit 1
secret=$(mktemp "$HOME/check-agent-user.XXXXXX") || exit 1
trap 'rm -rf "$work" "$org_work" "$secret" "$repo_file"' EXIT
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
expected_groups=$agent_name
getent group libvirt >/dev/null && expected_groups+=" libvirt"
expect_ok "its groups are: $expected_groups" [ "$(id -Gn "$agent_name")" = "$expected_groups" ]
# Its systemd manager keeps the groups that it started with.
expect_ok "running agents have the same groups (if not, restart its systemd manager)" agent "[ \"\$(id -Gn)\" = '$expected_groups' ]"

echo "== Isolation"
expect_refused "cannot list $HOME" "$denied" agent "ls '$HOME'"
expect_refused "cannot read a file in $HOME" "$denied" agent "cat '$secret'"
expect_refused "cannot write in $HOME" "$denied" agent "touch '$HOME/check-agent-user'"
expect_refused "cannot use sudo" 'password|authentication|sudoers|not allowed' agent 'sudo -n true'
expect_refused "cannot reach the user's runtime directory" "$denied" agent "ls /run/user/$(id -u)"
expect_refused "cannot signal the user's processes" 'not permitted' agent "kill -0 $$"
if [ -d /srv/nfs ]; then
    expect_refused "cannot enter /srv/nfs" "$denied" agent 'ls /srv/nfs'
else
    echo "skip  /srv/nfs does not exist"
fi
if [ -S /tmp/.X11-unix/X0 ]; then
    # The server's first byte is 1 if it accepts a client that has no key.
    expect_refused "cannot use the user's X11 display" 'no access|Permission denied' agent "python3 -c '
import socket, struct
s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(\"/tmp/.X11-unix/X0\")
s.send(struct.pack(\"<BxHHHHxx\", 0x6c, 11, 0, 0, 0)); raise SystemExit(None if s.recv(1) == b\"\\x01\" else \"no access\")'"
else
    echo "skip  no X11 display to try"
fi

echo "== Test VMs"
if getent group libvirt >/dev/null; then
    expect_ok "can manage the system's libvirt" agent 'virsh -c qemu:///system list'
    if agent 'command -v kslauncher' >/dev/null 2>&1; then
        expect_ok "kslauncher doctor finds no problem" agent 'kslauncher doctor'
    else
        warn "kslauncher is not installed for $agent_name. To install it, clone it to $code_dir/kslauncher, and run:"
        echo "      cd $code_dir/kslauncher && agent-run uv tool install --editable . --force"
    fi
    # Without the hook, QEMU starts, and either fails to open $work or sees only that.
    vm=check-agent-user-$$
    cat >"$work/vm.xml" <<EOF
<domain type='qemu'>
    <name>$vm</name>
    <memory unit='MiB'>64</memory>
    <os><type arch='x86_64' machine='q35'>hvm</type></os>
    <devices>
        <filesystem type='mount' accessmode='mapped'><source dir='$work'/><target dir='work'/></filesystem>
    </devices>
</domain>
EOF
    expect_refused "libvirt's hook refuses a VM with a host directory" 'refuses to start' agent 'virsh -c qemu:///system create vm.xml'
    agent "virsh -c qemu:///system destroy $vm" >/dev/null 2>&1
    pool="virsh -c qemu:///system pool-define-as $vm dir --target $work"
    unpool="virsh -c qemu:///system pool-undefine $vm"
    expect_refused "agent cannot define a storage pool" 'access denied' agent "$pool"
    me "$unpool" >/dev/null 2>&1
    expect_ok "user can define a storage pool" me "$pool && $unpool"
    expect_ok "agent can create and delete a disk" agent "virsh -c qemu:///system vol-create-as default $vm.qcow2 1M --format qcow2 && virsh -c qemu:///system vol-delete $vm.qcow2 default"
    guard=/usr/local/libexec/refuse-libvirt-commands
    expect_ok "both harnesses run the hook that refuses virsh commands" agent "grep -q $guard ~/.claude/settings.json && grep -q $guard ~/.gemini/config/hooks.json"
    expect_ok "it refuses for claude code" agent "echo '{\"tool_input\": {\"command\": \"virsh -c x attach-disk y\"}}' | $guard | grep '\"permissionDecision\": \"deny\"'"
    expect_ok "it refuses for antigravity" agent "echo '{\"toolCall\": {\"args\": {\"CommandLine\": \"virsh -c x attach-disk y\"}}}' | $guard | grep '\"decision\": \"deny\"'"
    expect_ok "it allows other commands" agent "[ \"\$(echo '{\"toolCall\": {\"args\": {\"CommandLine\": \"virsh list\"}}}' | $guard)\" = '{}' ]"
else
    echo "skip  there is no libvirt group"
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
expect_ok "other users are kept out" me '[ "$(stat -c %a its.txt | tail -c 2)" = 0 ]'
both_edit_org() {
    cd "$org_work" && echo one >inbox.org &&
        agent-run bash -c 'echo two >>inbox.org && echo one >note.org' &&
        echo two >>note.org
}
expect_ok "user and agent both edit files in $org_dir" both_edit_org

echo "== Git"
git_id='git config user.name check; git config user.email check@example.invalid'
expect_ok "user creates a repository" me "git init -q repo && cd repo && $git_id && echo a >a && git add . && git commit -qm 1"
expect_ok "agent reads its history" agent_in_repo 'git log --oneline && git diff'
expect_refused "agent cannot commit" "$denied" agent_in_repo 'echo b >>a && git commit -qam 2'
expect_refused "agent cannot stage" "$denied" agent_in_repo 'git add a'
expect_refused "agent cannot write to .git" "$denied" agent_in_repo 'touch .git/hooks/check || touch .git/check || echo >>.git/config'
expect_ok "agent's edit shows as a change" agent_in_repo '[ "$(git status --porcelain)" = " M a" ]'
expect_ok "user commits the agent's edit" me 'cd repo && git commit -qam 2 && git switch -qc topic && git gc -q'
expect_refused "agent still cannot commit" "$denied" agent_in_repo 'echo c >>a && git commit -qam 3'
expect_ok "user creates another repository" me 'git init -q repo2 && mkdir repo2/sub'
expect_refused "agent started in a subdirectory cannot write to .git" "$denied" agent_in_sub 'touch ../.git/check'
# Without GIT_OPTIONAL_LOCKS=0, git status would replace the index, since the
# file's time has changed. The agent starts outside, so .git is still writable.
expect_ok "agent's git status elsewhere does not take over the index" me "git init -q repo3 && cd repo3 && $git_id && echo a >a && git add . && git commit -qm 1 && touch -d '1 hour ago' a && cd .. && agent-run git -C repo3 status && [ -O repo3/.git/index ]"
expect_ok "agent clones it" agent 'git clone -q repo clone'
expect_ok "user commits in the agent's clone" me "cd clone && $git_id && echo g >>a && git commit -qam 4"

echo "== $homelab_repo"
repo_file=$homelab_repo/check-agent-user.$$
expect_ok "agent reads its history" agent "git -C '$homelab_repo' log -1 && git -C '$homelab_repo' status"
expect_ok "user and agent both edit a file that the agent creates" both_edit_repo
expect_refused "agent cannot write to .git" "$denied" agent "touch '$homelab_repo/.git/check-agent-user'"
expect_refused "agent cannot stage" "$denied" agent "git -C '$homelab_repo' add '$repo_file'"
rm -f "$repo_file" "$homelab_repo/.git/check-agent-user"

echo "== Tools and harnesses"
expect_ok "mise's tools are installed" agent 'cd && mise install --dry-run-code && node --version && uv --version'
expect_ok "align-tables works" agent 'printf "| a | b |\n|-|-|\n| long | c |\n" >t.md && align-tables t.md && grep -qx "| a    | b |" t.md'
expect_ok "both harnesses have their instructions" agent 'cd && grep -q "You Run as a Separate User" .claude/CLAUDE.md && cmp .claude/CLAUDE.md .gemini/GEMINI.md'
expect_ok "claude code starts in auto mode" agent 'grep "\"defaultMode\": \"auto\"" ~/.claude/settings.json'

# What Antigravity's file tools do, followed by its hook.
expect_ok "antigravity's hook shares the files it creates" agent 'mkdir -m 750 agy && (umask 027 && echo one >agy/f && chmod 640 agy/f) &&
    printf "{\"toolCall\":{\"args\":{\"Path\":\"%s\"}}}" "$PWD/agy/f" | /usr/local/libexec/antigravity-share-file &&
    grep -q antigravity-share-file ~/.gemini/config/hooks.json'
expect_ok "user edits them" me 'echo two >>agy/f && echo two >agy/new'

echo "== Graphical programs"
if agent 'command -v agent-kwin' >/dev/null 2>&1; then
    # In one agent-run, since the desktop stops when agent-run does. Without the
    # accessibility service, which finds things by name, "element query" fails.
    in_desktop() { agent "agent-kwin session start && $1; status=\$?; agent-kwin session stop; exit \$status"; }
    expect_ok "a virtual desktop starts and makes screenshots" in_desktop 'agent-kwin screen capture'
    expect_ok "its accessibility service works" in_desktop 'agent-kwin element query'
else
    echo "skip  agent-kwin is not installed"
fi

echo "== Terminal"
# Runs a command in a new terminal. Without input, it closes the terminal when
# the command prints "ready".
in_terminal() {
    (cd "$work" && TERM=xterm-256color COLORTERM=truecolor python3 -c '
import os, pty, sys
pid, fd = pty.fork()
if pid == 0:
    os.execvp(sys.argv[1], sys.argv[1:])
output = b""
while b"ready" not in output:
    try:
        output += os.read(fd, 1024)
    except OSError:
        break
os.close(fd)
sys.stdout.buffer.write(output)
sys.exit(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) % 256)' "$@")
}
# Only a command that controls its terminal can open /dev/tty, and gets Ctrl-C.
expect_ok "a command in a terminal gets one that it controls" in_terminal agent-run bash -c ': </dev/tty && [ -t 0 ] && [ -t 1 ] && [ "$TERM $COLORTERM" = "xterm-256color truecolor" ]'
expect_ok "a command in a pipe does not" agent '[ ! -t 0 ] || [ ! -t 1 ]'
in_terminal agent-run false >/dev/null 2>&1
expect_ok "its exit status is passed on" [ "$?" -eq 1 ]
closed="96$$"
output=$(in_terminal agent-run bash -c "trap '' HUP TERM; setsid sleep $closed.1 & printf 'rea%s' dy; sleep $closed.2; sleep $closed.3")
if [[ "$output" == *ready* ]]; then
    expect_ok "closing the terminal stops everything it started" none_running "sleep $closed"
else
    fail "the command to close the terminal of did not start: ${output:0:200}"
fi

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
    expect_ok "stopping agent-run stops everything it started" none_running "sleep $marker"
    sleep 1
    dumps_after=$(find /var/lib/systemd/coredump -name "core.*.$agent_uid.*" 2>/dev/null | wc -l)
    expect_ok "stopping it writes no core dump" [ "$dumps_after" -le "$dumps_before" ]
else
    fail "the processes to stop did not start"
fi
# Stop agent-run before its service exists. That moment is too short to hit, so a
# stand-in for sudo makes it longer.
early="97$$"
mkdir "$work/bin"
cat >"$work/bin/sudo" <<'EOF'
#!/bin/bash
[[ "$*" == *systemd-run* ]] && sleep 1
exec /usr/bin/sudo "$@"
EOF
chmod +x "$work/bin/sudo"
(cd "$work" && PATH="$work/bin:$PATH" exec agent-run sleep "$early") >/dev/null 2>&1 &
sleep 0.5
kill -TERM "$!"
wait "$!"
sleep 1.5
expect_ok "stopping agent-run early leaves nothing running" none_running "^sleep $early"
# After a failure, do not leave them behind.
agent "pkill -KILL -f '^sleep ($marker|$early|$closed)'" >/dev/null 2>&1

echo
if [ "$failures" -eq 0 ]; then echo "All checks passed."; else echo "$failures checks failed."; fi
[ "$failures" -eq 0 ]
