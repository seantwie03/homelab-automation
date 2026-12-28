local diagnostic_actions = require('config.actions.diagnostics')
local eq = MiniTest.expect.equality
local new_set = MiniTest.new_set

local original_jump
local original_normal

local T = new_set({
    hooks = {
        pre_case = function()
            original_jump = vim.diagnostic.jump
            original_normal = vim.cmd.normal
        end,
        post_case = function()
            vim.diagnostic.jump = original_jump
            vim.cmd.normal = original_normal
        end,
    },
})

T['next_diagnostic() / prev_diagnostic()'] = new_set()

T['next_diagnostic() / prev_diagnostic()']['jumps without float and centers when a diagnostic exists'] = function()
    local calls = {}
    vim.diagnostic.jump = function(opts)
        table.insert(calls, { 'jump', opts })
        return { lnum = 10, message = 'error' }
    end
    vim.cmd.normal = function(args)
        table.insert(calls, { 'normal', args })
    end

    diagnostic_actions.next_diagnostic()
    diagnostic_actions.prev_diagnostic()

    eq(calls, {
        { 'jump', { count = 1 } },
        { 'normal', { 'zz', bang = true } },
        { 'jump', { count = -1 } },
        { 'normal', { 'zz', bang = true } },
    })
end

T['next_diagnostic() / prev_diagnostic()']['does not center when there is no diagnostic'] = function()
    local centered = false
    vim.diagnostic.jump = function()
        return nil
    end
    vim.cmd.normal = function()
        centered = true
    end

    eq(diagnostic_actions.next_diagnostic(), nil)
    eq(centered, false)
end

return T
