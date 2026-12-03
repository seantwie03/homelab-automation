# mise

Installs mise, the version manager for development tools whose version can differ from project to project, into `/usr/local` for every user. The `pinned_install` role installs it from `mise_pinned_tools` in `vars/main.yml`: the static `musl` build from mise's GitHub release, with its bash completion, which `mise completion bash` generates once per version. The completion calls back into `mise` and needs no other tool.

The role installs only mise. It configures nothing, so mise manages no tools until a configuration names some.

## Updating

Change the version, URL, and checksum together in `vars/main.yml`, taking the checksum from GitHub's digest of the asset, as the comment there shows. mise also publishes the checksums of each release in `SHASUMS256.asc`, signed by its release key. Check that the new checksum is the one mise signed, with a keyring of its own:

```sh
export GNUPGHOME=$(mktemp -d)
gpg --keyserver hkps://keys.openpgp.org --recv-keys 24853EC9F655CE80B48E6C3A8B81C9D17413A06D
gh release download vVERSION --repo jdx/mise --pattern SHASUMS256.asc
gpg --verify SHASUMS256.asc
gpg --decrypt SHASUMS256.asc | grep linux-x64-musl.tar.gz
```

Expected: `Good signature from "mise releases <release@mise.jdx.dev>"`, with primary key fingerprint `2485 3EC9 F655 CE80 B48E 6C3A 8B81 C9D1 7413 A06D`, the fingerprint mise's installation docs give, and the checksum in `vars/main.yml`.

Do not run `mise self-update`. mise belongs to root, so other users cannot, and root would replace the pinned binary in place, outside the versions `pinned_install` keeps.

## Standard Fedora

Works unchanged: it writes only under `/usr/local`.
