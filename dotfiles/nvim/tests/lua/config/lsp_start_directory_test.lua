local config_dir = vim.fn.stdpath('config')
local eq = MiniTest.expect.equality

local original_start = vim.lsp.rpc.start
local started

local T = MiniTest.new_set({
    hooks = {
        pre_case = function()
            started = nil
            vim.lsp.rpc.start = function(cmd, _, options)
                started = { program = cmd[1], options = options }
            end
        end,
        post_case = function()
            vim.lsp.rpc.start = original_start
        end,
    },
})

local servers = { ts_ls = 'typescript-language-server', angularls = 'ngserver' }

for server, program in pairs(servers) do
    T[server .. ' starts in the project root'] = function()
        local config = dofile(config_dir .. '/lsp/' .. server .. '.lua')
        config.cmd({}, { root_dir = '/tmp/project' })
        eq(started, { program = program, options = { cwd = '/tmp/project' } })
    end
end

T['ts_ls starts without a project root'] = function()
    dofile(config_dir .. '/lsp/ts_ls.lua').cmd({}, nil)
    eq(started, { program = 'typescript-language-server', options = {} })
end

return T
