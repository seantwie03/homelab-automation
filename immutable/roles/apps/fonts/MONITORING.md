# fonts Role - Monitoring

```sh
readlink /usr/local/lib/{iosevka-curly,ubuntu-font-family,mplus-1code}/current
fc-match "Iosevka Curly"
fc-match "Ubuntu Mono"
fc-match "M PLUS 1 Code"
find /usr/local/share/fonts -xtype l
```

Expected: each `current` names the version in `vars/main.yml`; `fc-match` prints `IosevkaCurly-Regular.ttf: "Iosevka Curly" "Regular"`, `UbuntuMono-R.ttf: "Ubuntu Mono" "Regular"`, and `MPLUS1Code.ttf: "M PLUS 1 Code" "Regular"`; and `find` prints nothing, since it lists dangling links. If `fc-match` names another font, run `fc-cache --verbose` as the user and check that the font's directory under `/usr/local/share/fonts` is listed.
