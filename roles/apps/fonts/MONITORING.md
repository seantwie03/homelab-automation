# fonts Role - Monitoring

```sh
readlink /usr/local/lib/{iosevka-curly,iosevka-ss12,symbols-nerd-font}/current
for font in "Iosevka Curly" "Iosevka SS12" "Symbols Nerd Font" "Inter" sans-serif serif monospace; do
    fc-match "$font" family
done
find /usr/local/share/fonts -xtype l
```

Expected: each `current` names the version in `vars/main.yml`. `fc-match` prints the name it was given for the first four, then `Noto Sans`, `Noto Serif`, and `Noto Sans Mono`. `find` prints nothing, since it lists dangling links.
