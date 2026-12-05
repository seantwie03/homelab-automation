# mise

Installs mise, the version manager for development tools whose version can differ from project to project, into `/usr/local` for every user, and configures it for all of them. Runtime roles, such as `nodejs`, depend on this role, pin their tools' versions in `/etc/mise/conf.d/<role>.toml`, and install them with the `install` entry point.

## Installing mise

The `pinned_install` role installs mise from `mise_pinned_tools` in `vars/main.yml`: the static `musl` build from mise's GitHub release, with its bash completion, which `mise completion bash` generates once per version. The completion calls back into `mise` and needs no other tool.

## Configuration for every user

- `/etc/mise/config.toml` turns off automatic installs, so a project's version files never make mise download what they name; a user runs `mise install` in the project instead. It also lets `.nvmrc` and `.node-version` select Node.js versions, and `rust-toolchain.toml` a Rust toolchain, so mise's shims agree with rustup's proxies.
- `/etc/profile.d/mise.sh` puts `~/.local/share/mise/shims` on login shells' `PATH`, and `/usr/local/lib/environment.d/60-mise.conf` puts it on the desktop session's, for programs started outside a shell, such as editors' language servers. The file is not in `/etc/environment.d`: PAM reads that directory too, without expanding variables, so `$HOME` and `$PATH` there would leave every login, `su`, and `sudo` session with a broken `PATH`. A shim runs the version the current directory selects, so it also serves scripts and non-interactive commands.

Each user's tools install into that user's home directory, `~/.local/share/mise`.

## The install entry point

```yaml
- name: node.js, bun, and pnpm are installed for {{ user }}
  ansible.builtin.include_role:
    name: mise
    tasks_from: install
  vars:
    mise_user: "{{ user }}"
```

It runs `mise install` as `mise_user`, from that user's home directory, since mise also reads the configuration of the current directory, and installs every tool the configuration under `/etc/mise` pins. `mise install --dry-run-code` decides first, so the task reports a change only when a tool was missing. `meta/argument_specs.yml` describes both entry points.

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

Works unchanged: it writes only under `/etc` and `/usr/local`.
