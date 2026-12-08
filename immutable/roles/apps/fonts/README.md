# Fonts

Installs the fonts the desktop does not ship: Iosevka Curly, Kitty's font and Emacs's first choice, and Ubuntu Mono and M+ 1 Code, terminal fonts to switch to. Each comes from upstream's release through the `pinned_install` role, into `/usr/local/lib/<name>/<version>`, linked into `/usr/local/share/fonts`, where fontconfig finds it.

## Which fonts

- **The desktop's fonts** come from the image: Noto Sans, Noto Sans Mono, and Noto Serif, which KDE uses by default, Noto Color Emoji, Hack, Liberation, Open Sans, and URW's PostScript fonts.
- **Fonts web pages name** without serving them also come from the image: Cascadia Mono, Roboto, and Lato. See the images README.
- **Terminal fonts to switch to:** Ubuntu Mono, with the rest of the classic Ubuntu family, and M+ 1 Code, whose variable font holds every weight from Thin to Bold. Kitty's `font_family`, in `dotfiles/kitty/kitty.conf`, selects the font, and `kitten choose-fonts` previews every installed monospace font before writing the choice there. Emacs falls back to Ubuntu Mono when Iosevka Curly is missing.
- **Nerd Font icons** need no font here. Kitty bundles Symbols Nerd Font Mono and uses it when no system font has the icons, so Neovim's icons, such as its status line's, show in Kitty. In another terminal, such as Konsole, they show as boxes.
- **Other fonts:** Fedora packages some, such as Adobe's Source Sans, Source Serif, and Source Code Pro, which would go in the image. Fonts Fedora does not package go here, as pinned releases.

## How fonts are installed

Each font's entry in `fonts_pinned_tools`, in `vars/main.yml`, links a directory into `/usr/local/share/fonts` with an `integration_links` entry; the `pinned_install` README describes the fields. Usually it is the whole version directory, with a `src` of `.`. Ubuntu Mono's zip also holds macOS metadata files named `._*.ttf`, under `__MACOSX/`, so its entry links only the zip's font directory, `ubuntu-font-family-0.83`. M+ 1 Code is a single font file, `format: file`, saved in its version directory as `MPLUS1Code.ttf`, and the whole directory is linked. The link keeps its name across versions and resolves to the new version once `current` switches. Fontconfig rescans a font directory whose modification time changed, and the new version's directory has its own, so applications pick up a new version without the role doing anything more.

Each user's fontconfig caches the fonts the first time an application looks for them. The system cache, `/usr/lib/fontconfig/cache`, is part of the read-only image, so the role has no cache to rebuild.

## Updating Iosevka Curly

Iosevka Curly changes only when its version in `fonts_pinned_tools` changes. Find the latest release and GitHub's digest of its hinted TTF package, the one Kitty has always rendered:

```sh
gh api repos/be5invis/Iosevka/releases/latest \
    --jq '.tag_name, (.assets[] | select(.name | startswith("PkgTTF-IosevkaCurly-")) | "\(.name) \(.digest)")'
```

Then change the version, URL, and checksum together. Each version is a 170 MB download that unpacks to about 620 MB, and `pinned_install` keeps the previous version, so going back is the same change in reverse.

## Ubuntu Mono

Ubuntu Mono comes from Canonical's zip of the classic Ubuntu font family, version 0.83, released in 2011 and never since updated. Canonical's later Ubuntu Sans Mono is a separate family, published on GitHub as `canonical/Ubuntu-Sans-Mono-fonts`. The zip's checksum is pinned in `vars/main.yml`. If Canonical ever changes the file, the run fails at the checksum; compare the new file's contents before pinning its checksum:

```sh
curl -fsSLO https://assets.ubuntu.com/v1/0cef8205-ubuntu-font-family-0.83.zip
sha256sum 0cef8205-ubuntu-font-family-0.83.zip
```

## Updating M+ 1 Code

M+ 1 Code comes from the M+ project's repository, `coz-m/MPLUS_FONTS`, which publishes no releases. The entry pins the variable font, `fonts/MPLUS1Code/variable/MPLUS1Code[wght].ttf`, at a commit. Find the latest commit that changed it, then download it at that commit and take its checksum and its own version, the `Version` in its name table:

```sh
gh api 'repos/coz-m/MPLUS_FONTS/commits?path=fonts/MPLUS1Code/variable/MPLUS1Code%5Bwght%5D.ttf&per_page=1' \
    --jq '.[0] | .sha, .commit.committer.date, .commit.message'
curl -fsSL -o /tmp/MPLUS1Code.ttf \
    'https://raw.githubusercontent.com/coz-m/MPLUS_FONTS/SHA/fonts/MPLUS1Code/variable/MPLUS1Code%5Bwght%5D.ttf'
sha256sum /tmp/MPLUS1Code.ttf
fc-query -f '%{fontversion}\n' /tmp/MPLUS1Code.ttf | head -1
```

`fontversion` is the version times 65536, so 72090 is 1.100. Then set the URL's commit, the checksum, and the version, as the font's version, a hyphen, and the commit's first eight characters, such as `1.100-616fd674`. Upstream fixes can leave the font's version unchanged, as the 2026-11-29 fix did, so the commit keeps each version's directory distinct.

## Standard Fedora

The role works on standard Fedora too: fontconfig searches `/usr/local/share/fonts` there as well.
