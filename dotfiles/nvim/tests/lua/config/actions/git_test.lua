local git_actions = require('config.actions.git')
local eq = MiniTest.expect.equality
local new_set = MiniTest.new_set

local original_diff
local original_gitsigns
local original_normal
local original_schedule

local T = new_set({
    hooks = {
        pre_case = function()
            original_diff = vim.wo.diff
            original_gitsigns = package.loaded['gitsigns']
            original_normal = vim.cmd.normal
            original_schedule = vim.schedule
        end,
        post_case = function()
            vim.wo.diff = original_diff
            package.loaded['gitsigns'] = original_gitsigns
            vim.cmd.normal = original_normal
            vim.schedule = original_schedule
        end,
    },
})

T['next_hunk() / prev_hunk()'] = new_set()

T['next_hunk() / prev_hunk()']['jumps via gitsigns and centers outside diff mode'] = function()
    vim.wo.diff = false
    local calls = {}
    vim.schedule = function(fn)
        fn()
    end
    vim.cmd.normal = function(args)
        table.insert(calls, { 'normal', args })
    end
    package.loaded['gitsigns'] = {
        nav_hunk = function(direction, opts, callback)
            table.insert(calls, { 'nav_hunk', direction, opts })
            callback(nil)
        end,
    }

    git_actions.next_hunk()
    git_actions.prev_hunk()

    eq(calls, {
        { 'nav_hunk', 'next', { count = 1 } },
        { 'normal', { 'zz', bang = true } },
        { 'nav_hunk', 'prev', { count = 1 } },
        { 'normal', { 'zz', bang = true } },
    })
end

T['next_hunk() / prev_hunk()']['skips centering when gitsigns reports an error'] = function()
    vim.wo.diff = false
    local centered = false
    vim.schedule = function(fn)
        fn()
    end
    vim.cmd.normal = function()
        centered = true
    end
    package.loaded['gitsigns'] = {
        nav_hunk = function(_direction, _opts, callback)
            callback('no hunks')
        end,
    }

    git_actions.next_hunk()

    eq(centered, false)
end

T['next_hunk() / prev_hunk()']['uses native diff motions and centers in diff mode'] = function()
    vim.wo.diff = true
    local calls = {}
    vim.cmd.normal = function(args)
        table.insert(calls, args)
    end

    git_actions.next_hunk()
    git_actions.prev_hunk()

    eq(calls, {
        { '1]c', bang = true },
        { 'zz', bang = true },
        { '1[c', bang = true },
        { 'zz', bang = true },
    })
end

return T
