local M = {}

local function jump_hunk(direction, diff_motion)
    if vim.wo.diff then
        vim.cmd.normal({ vim.v.count1 .. diff_motion, bang = true })
        vim.cmd.normal({ 'zz', bang = true })
        return
    end

    local gitsigns = require('gitsigns')
    gitsigns.nav_hunk(direction, { count = vim.v.count1 }, function(err)
        if not err then
            vim.schedule(function()
                vim.cmd.normal({ 'zz', bang = true })
            end)
        end
    end)
end

function M.next_hunk()
    jump_hunk('next', ']c')
end

function M.prev_hunk()
    jump_hunk('prev', '[c')
end

return M
