local M = {}
local project = require('config.project')

local function current_file_path()
    local path = vim.api.nvim_buf_get_name(0)

    if path == '' then
        vim.notify('Current buffer is not visiting a file', vim.log.levels.ERROR)
        return nil
    end

    return path
end

local function project_relative_path(path)
    local root = project.find_root(path)
    return root and vim.fs.relpath(root, path) or path
end

function M.copy_file_name()
    local path = current_file_path()
    if not path then
        return
    end

    local name = vim.fs.basename(path)
    vim.fn.setreg('+', name)
    vim.notify('Copied file name: ' .. name)

    return name
end

function M.copy_project_relative_file_path()
    local path = current_file_path()
    if not path then
        return
    end

    local copied_path = project_relative_path(path)
    vim.fn.setreg('+', copied_path)
    vim.notify('Copied file path: ' .. copied_path)

    return copied_path
end

function M.copy_with_context()
    local path = current_file_path()
    if not path then
        return
    end

    local copied_path = project_relative_path(path)
    local mode = vim.fn.mode()
    local is_visual = mode == 'v' or mode == 'V' or mode == '\22'
    local start_line
    local code
    local label

    if is_visual then
        start_line = math.min(vim.fn.line('v'), vim.fn.line('.'))
        local lines = vim.fn.getregion(vim.fn.getpos('v'), vim.fn.getpos('.'), { type = mode })
        code = table.concat(lines, '\n')
        label = 'selection'
    else
        start_line = vim.fn.line('.')
        code = vim.api.nvim_get_current_line()
        label = 'line'
    end

    local lang = vim.bo.filetype
    local context = string.format('%s:%d\n```%s\n%s\n```', copied_path, start_line, lang, code)
    vim.fn.setreg('+', context)
    vim.notify(string.format('Copied %s with context: %s:%d', label, copied_path, start_line))

    return context
end

return M
