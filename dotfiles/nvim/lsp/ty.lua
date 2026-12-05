---@brief
---
--- https://github.com/astral-sh/ty
---
--- `ty`, Astral's Python type checker and language server. It type-checks and
--- provides completions, hover, navigation, rename, and code actions; Ruff
--- formats.
---
--- `useUv = 'scripts'` lets ty prepare an environment with uv for each PEP 723
--- script, from the `# /// script` block that `uv add --script` writes, and
--- install the script's dependencies when the file is saved. It is
--- experimental, and applies only to files with that block.

local root_markers = {
    'ty.toml',
    'pyproject.toml',
    'setup.py',
    'setup.cfg',
    'requirements.txt',
    '.git',
}

--- The project's root, or for a script outside any project, the script's own
--- directory. ty reports diagnostics only for files inside its workspace, so a
--- script opened from another directory would otherwise get none. An unnamed
--- buffer gets no client.
---@param bufnr integer
---@param on_dir fun(root_dir?: string)
local function root_dir(bufnr, on_dir)
    local fname = vim.api.nvim_buf_get_name(bufnr)
    if fname == '' then
        return
    end
    on_dir(vim.fs.root(fname, root_markers) or vim.fs.dirname(fname))
end

---@type vim.lsp.Config
return {
    cmd = { 'ty', 'server' },
    filetypes = { 'python' },
    root_dir = root_dir,
    init_options = {
        experimental = {
            useUv = 'scripts',
        },
    },
}
