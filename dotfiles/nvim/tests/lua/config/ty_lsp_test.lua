local config_dir = vim.fn.stdpath('config')
local config = dofile(config_dir .. '/lsp/ty.lua')
local servers = require('config.lsp_servers')
local eq = MiniTest.expect.equality

local temp_dir
local buffers = {}

-- Returns a buffer named PATH, creating the file and its directory.
local function buffer_for(path)
    vim.fn.mkdir(vim.fs.dirname(path), 'p')
    vim.fn.writefile({}, path)
    local bufnr = vim.api.nvim_create_buf(false, true)
    vim.api.nvim_buf_set_name(bufnr, path)
    table.insert(buffers, bufnr)
    return bufnr
end

-- Returns the root directory config.root_dir reports for BUFNR, and whether it
-- reported one at all.
local function root_for(bufnr)
    local called, root = false, nil
    config.root_dir(bufnr, function(dir)
        called, root = true, dir
    end)
    return root, called
end

local T = MiniTest.new_set({
    hooks = {
        pre_case = function()
            temp_dir = vim.fn.tempname()
            vim.fn.mkdir(temp_dir, 'p')
        end,
        post_case = function()
            for _, bufnr in ipairs(buffers) do
                if vim.api.nvim_buf_is_valid(bufnr) then
                    vim.api.nvim_buf_delete(bufnr, { force = true })
                end
            end
            buffers = {}
            vim.fn.delete(temp_dir, 'rf')
        end,
    },
})

T['ty is installed and configured for Python'] = function()
    eq(servers.ty, 'ty')
    eq(servers.pyright, nil)
    eq(config.cmd, { 'ty', 'server' })
    eq(config.filetypes, { 'python' })
    eq(config.init_options.experimental.useUv, 'scripts')
end

T['root_dir()'] = MiniTest.new_set()

T['root_dir()']['uses the project root for a file in a project'] = function()
    local project = temp_dir .. '/project'
    vim.fn.mkdir(project, 'p')
    vim.fn.writefile({}, project .. '/pyproject.toml')

    local root, called = root_for(buffer_for(project .. '/src/app/main.py'))

    eq(called, true)
    eq(root, assert(vim.uv.fs_realpath(project)))
end

T['root_dir()']['uses the directory of a script outside any project'] = function()
    local root, called = root_for(buffer_for(temp_dir .. '/scripts/one_off.py'))

    eq(called, true)
    eq(root, assert(vim.uv.fs_realpath(temp_dir .. '/scripts')))
end

T['root_dir()']['starts no client for an unnamed buffer'] = function()
    local bufnr = vim.api.nvim_create_buf(false, true)
    table.insert(buffers, bufnr)

    local _, called = root_for(bufnr)

    eq(called, false)
end

return T
