"""What the user can do in a terminal."""

import re
import shlex
from pathlib import Path

from capabilities import run

# Runs a shell in a terminal of its own, since an interactive one complains without.
LOGIN_SHELL = """
import os, pty, sys
status = pty.spawn(["bash", "--login", "-i", "-c", "true"])
sys.exit(os.waitstatus_to_exitcode(status))
"""

# Such as a color, or a whole sequence that sets the window's title.
TERMINAL_CONTROL = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # up to BEL or ST
    r"|\x1b\[[0-?]*[ -/]*[@-~]"
    r"|\x1b[ -/]*[0-~]"
)

# Waits for a type error, which proves that the server attached and found
# TypeScript. On a new host, Neovim first installs its plugins and servers in the
# background, and a file opened before that gets no server until it is reopened.
# The installation starts after VimEnter, so the script must not wait before it.
WAIT_FOR_DIAGNOSTIC = """
local function wait(seconds, what, condition)
    if not vim.wait(seconds * 1000, condition, 200) then
        io.stderr:write('no ' .. what .. ' after ' .. seconds .. ' s\\n')
        vim.cmd('cquit 1')
    end
end
local function check()
    if vim.fn.executable('typescript-language-server') == 0 then
        wait(240, 'typescript-language-server', function()
            return vim.fn.executable('typescript-language-server') == 1
        end)
        vim.cmd.edit()
    end
    wait(30, 'ts_ls client', function()
        return #vim.lsp.get_clients({ bufnr = 0, name = 'ts_ls' }) > 0
    end)
    wait(30, 'type error from ts_ls', function()
        return vim.iter(vim.diagnostic.get(0)):any(function(diagnostic)
            return diagnostic.message:find('not assignable to type', 1, true) ~= nil
        end)
    end)
    vim.cmd('qall!')
end
vim.api.nvim_create_autocmd('VimEnter', { callback = vim.schedule_wrap(check) })
"""


def test_a_login_shell_starts_without_messages() -> None:
    output = run(f"python3 -c {shlex.quote(LOGIN_SHELL)}")
    # What the first shell after a boot prints, when .bashrc starts an SSH agent, is fine.
    messages = [
        line
        for line in TERMINAL_CONTROL.sub("", output).splitlines()
        if line.strip() and not line.startswith("Agent pid ")
    ]
    assert not messages, output


def test_neovim_shows_a_type_error_in_a_typescript_project(tmp_path: Path) -> None:
    (tmp_path / "package-lock.json").write_text("{}\n")
    (tmp_path / "tsconfig.json").write_text("{}\n")
    (tmp_path / "wrong.ts").write_text('export const count: number = "text";\n')
    script = tmp_path / "wait.lua"
    script.write_text(WAIT_FOR_DIAGNOSTIC)
    run(f"nvim --headless wrong.ts -c 'luafile {script}'", timeout=330, cwd=tmp_path)
