# Fonts

Installs fonts for every user: Fedora's packages where Fedora has them, and pinned releases through the `pinned_install` role where it does not.

## Which fonts

- **Monospaced:** Iosevka Curly is the default in Kitty, Emacs, and Ghostty. Iosevka SS12, Iosevka in the style of Ubuntu Mono, is the one to switch to, and Emacs's fallback.
- **Desktop interface:** Noto Sans, which KDE uses by default, and which Waybar, Fuzzel, Wofi, and Dunst name.
- **Icons:** Symbols Nerd Font is the only Nerd Font. A program whose text font lacks an icon finds it there, so no text font needs a patched Nerd Font build. Emacs's `nerd-icons` uses its `Symbols Nerd Font Mono` family.
- **Web pages:** Cascadia Code, Cascadia Mono, DejaVu Sans Mono, Fira Code, Inter, JetBrains Mono, Lato, Roboto, Roboto Mono, and Source Code Pro, which pages name without serving them.

Do not install a whole collection, such as the Google Fonts repository. `sans-serif`, `serif`, and `monospace` stand for the best match among every installed font, and that collection made all three resolve to Arabic Noto fonts, so pages that asked for `monospace` got a proportional font.

## How fonts are installed

Each entry in `fonts_versioned_tools`, in `vars/main.yml`, links its version directory into `/usr/local/share/fonts`. Fontconfig notices the new version's directory by its modification time, so the role rebuilds no cache. One previous version stays installed.

## Updating the pinned fonts

Find the latest release and GitHub's digest of each asset, then change the version, URL, and checksum together. Both Iosevka fonts come from the same release.

```sh
gh api repos/be5invis/Iosevka/releases/latest \
    --jq '.tag_name, (.assets[] | select(.name | test("^PkgTTF-Iosevka(Curly|SS12)-")) | "\(.name) \(.digest)")'
gh api repos/ryanoasis/nerd-fonts/releases/latest \
    --jq '.tag_name, (.assets[] | select(.name == "NerdFontsSymbolsOnly.tar.xz") | "\(.name) \(.digest)")'
```
