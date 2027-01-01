return {
    'lewis6991/gitsigns.nvim',
    event = { 'BufReadPre', 'BufNewFile' },
    opts = {
        on_attach = function(bufnr)
            local gitsigns = require('gitsigns')
            local git_actions = require('config.actions.git')

            local function map(mode, lhs, rhs, desc)
                vim.keymap.set(mode, lhs, rhs, { buffer = bufnr, desc = desc })
            end

            map('n', ']c', git_actions.next_hunk, 'Next Git hunk')
            map('n', '[c', git_actions.prev_hunk, 'Previous Git hunk')
            map('n', '<leader>gp', gitsigns.preview_hunk, 'Preview hunk')
            map('n', '<leader>gP', gitsigns.diffthis, 'Diff file')
            map('n', '<leader>gs', gitsigns.stage_hunk, 'Stage hunk')
            map('n', '<leader>gS', gitsigns.stage_buffer, 'Stage file')
            map('n', '<leader>gr', gitsigns.reset_hunk, 'Reset hunk')
            map('n', '<leader>gR', gitsigns.reset_buffer, 'Reset file')
        end,
    },
}
