##########################################################################################
# bashrc
##########################################################################################
# Put mise shims on PATH for non-interactive SSH commands too.
[ -f /etc/profile.d/mise.sh ] && source /etc/profile.d/mise.sh

# If not running interactively, don't do anything
[[ $- != *i* ]] && return

[ -f /etc/bashrc ] && source /etc/bashrc
[ -f "$HOME"/.bash_functions ] && source $HOME/.bash_functions
[ -f "$HOME"/.bash_aliases ] && source $HOME/.bash_aliases

# Keep less attached to real files so follow mode works.
unset LESSOPEN

# User specific environment
export PATH="$HOME/.local/bin:$HOME/bin:$PATH"

# Toolchains installed into the home directory, when present
if [ -d "$HOME/.cargo/bin" ]; then
    export PATH="$HOME/.cargo/bin:$PATH"
fi
if [ -x "$HOME/.local/bin/fnm" ]; then
    eval "$("$HOME/.local/bin/fnm" env --use-on-cd --shell bash)"
fi
if [ -x "$HOME/.dotnet/dotnet" ]; then
    export DOTNET_ROOT="$HOME/.dotnet"
    export PATH="$DOTNET_ROOT:$DOTNET_ROOT/tools:$PATH"
fi
if [ -x "$HOME/.bun/bin/bun" ]; then
    export PATH="$HOME/.bun/bin:$PATH"
fi

######################################## Defaults ########################################
export EDITOR=nvim
export VISUAL=emacs

# Allow ctrl-S for history navigation (with ctrl-R)
stty -ixon

# check the window size after each command and, if necessary,
# update the values of LINES and COLUMNS.
shopt -s checkwinsize

PROMPT_COMMAND="history -a; history -n; $PROMPT_COMMAND"

# Notify the terminal about the current working directory.
# This allows Windows Terminal to open new splits in the same directory.
if is_wsl ; then
    PROMPT_COMMAND=${PROMPT_COMMAND:+"$PROMPT_COMMAND; "}'printf "\e]9;9;%s\e\\" "$(wslpath -w "$PWD")"'
fi

shopt -s autocd
shopt -s globstar
shopt -s nocaseglob

######################################## SSH Agent ########################################
if is_wsl; then
    alias ssh="ssh.exe"
    alias ssh-add="ssh-add.exe"
else
    if [ ! -S ~/.ssh/ssh_auth_sock ]; then
        eval "$(ssh-agent)"
        ln -sf "$SSH_AUTH_SOCK" ~/.ssh/ssh_auth_sock
    fi
    export SSH_AUTH_SOCK=~/.ssh/ssh_auth_sock
fi

######################################## History ########################################
HISTSIZE=
HISTFILESIZE=
HISTTIMEFORMAT="[%F %T] "
HISTCONTROL=ignoreboth:erasedups
HISTIGNORE="ls:pwd:history"

shopt -s histappend
shopt -s cmdhist
shopt -s histverify

######################################## Prevent Clobber ########################################
# Prevent Clobber by Commands
alias rm='rm -i'
alias cp='cp -i'
alias mv='mv -i'

# Prevent Clobber by Redirection - Bypass restriction with >|
set -o noclobber

######################################## Color ########################################
alias ls='ls --almost-all --color=auto'
alias grep='grep --color=auto'

eval "$(dircolors ~/.dircolors)"

# Add Color to Prompt
# This is a great breakdown for how to set the colors: https://chrisyeh96.github.io/2020/03/28/terminal-colors.html
#PS1='\[\033[0;34m\]\u\[\033[1;30m\]@\[\033[0;34m\]\h\[\033[1;30m\]:\[\033[0;36m\]\w\[\033[1;30m\]$ \[\033[0;30m\]'
#PS1='\[\033[0;34m\]\u\[\033[1;30m\]@\[\033[0;34m\]\h\[\033[1;30m\]:\[\033[0;36m\]\w\[\033[0;30m\]$ '

####################################### Completion #######################################
# Load AWS CLI completion if available
if command -v aws &> /dev/null && command -v aws_completer &> /dev/null; then
    complete -C '/usr/local/bin/aws_completer' aws
fi

if command -v terraform &> /dev/null; then
    complete -C /usr/bin/terraform terraform
fi

######################################## Variables ########################################
# Windows Home (WH) - This variable is the linux-style path to the windows user's home directory
if is_wsl ; then
    # Apparently wslpath or PowerShell returns a \r on the end of the path which causes 'cd $WH' to not work. I 'fixed'
    # that by adding a sed substitution to remove the \r
    WH=$(wslpath "$(powershell.exe -NoProfile -NonInteractive -Command \$env:USERPROFILE)" | sed 's/\r//')
    export WH
fi

# Use libvirt with Vagrant
export VAGRANT_DEFAULT_PROVIDER='libvirt'
