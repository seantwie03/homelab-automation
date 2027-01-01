######################################## bat ########################################
if command -v bat >/dev/null 2>&1 ; then
    alias cat='bat --paging=never --style=plain'
fi

alias vim='nvim'

################################### coding agents ###################################
# Run them as the agent user, where there is one. \claude and \agy run them as the
# current user.
if command -v agent-run >/dev/null 2>&1 ; then
    alias claude='agent-run claude'
    alias agy='agent-run agy'
fi
