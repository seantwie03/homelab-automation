# shellcheck shell=sh
# Managed by the mise role. Puts mise's shims on login shells' PATH, so each
# command runs the version the current directory selects.
case ":$PATH:" in
    *":$HOME/.local/share/mise/shims:"*) ;;
    *) PATH="$HOME/.local/share/mise/shims:$PATH" ;;
esac
