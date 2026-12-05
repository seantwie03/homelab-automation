# Managed by the dotnet role. App hosts, such as Mason's Roslyn language
# server, find the .NET runtime through DOTNET_ROOT, which mise's shims do not
# set.
export DOTNET_ROOT="$HOME/.local/share/mise/dotnet-root"
