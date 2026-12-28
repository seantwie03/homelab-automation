local M = {}

local function jump_diagnostic(step)
    local diagnostic = vim.diagnostic.jump({ count = step * vim.v.count1 })
    if diagnostic ~= nil then
        vim.cmd.normal({ 'zz', bang = true })
    end
    return diagnostic
end

function M.next_diagnostic()
    return jump_diagnostic(1)
end

function M.prev_diagnostic()
    return jump_diagnostic(-1)
end

return M
