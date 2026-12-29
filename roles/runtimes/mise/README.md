# mise

Installs mise into `/usr/local` and configures it for every user. Runtime roles, such as `python`, depend on this role to set system-wide default tool versions in `/etc/mise/conf.d/<role>.toml` and install them for each user through the `install` entry point. Those defaults serve one-off scripts, editor language servers, and any directory without its own config; a project's `mise.toml` (or supported version file) overrides them inside that project.

## Installing mise

The `pinned_install` role installs mise from `mise_pinned_release` in `vars/main.yml`: the static `musl` build from mise's GitHub release, with its bash completion, which `mise completion bash` generates once per version.

## Configuration for every user

- `/etc/mise/config.toml` turns off automatic installs, so a project's version files never make mise download what they name; a user runs `mise install` in the project instead. It also lets `.nvmrc` and `.node-version` select Node.js versions, and `rust-toolchain.toml` a Rust toolchain, so mise's shims agree with rustup's proxies. Python is not included because `uv` manages python versions.
- `/etc/profile.d/mise.sh` puts `~/.local/share/mise/shims` on login shells' `PATH`, and `/usr/local/lib/environment.d/60-mise.conf` puts it on the desktop session's, for programs started outside a shell, such as editors' language servers. The file is not in `/etc/environment.d`: PAM reads that directory too, without expanding variables, so `$HOME` and `$PATH` there would leave every login, `su`, and `sudo` session with a broken `PATH`. A shim runs the version the current directory selects, so it also serves scripts and non-interactive commands.
- Shell hook activation (`mise activate`) is intentionally not enabled. Environments such as Python `.venv` are not auto-activated on `cd`; inside a project, run project-scoped commands through `uv run ...` or `mise run ...`.

Each user's tools install into that user's home directory, `~/.local/share/mise`.

## The install entry point

For standard runtime roles whose tools take plain `name = "version"` pins and generate their own completions, pass `mise_conf_name` and `mise_tools` alongside `mise_user`:

```yaml
- name: python tools are installed with mise for {{ user }}
  ansible.builtin.include_role:
    name: mise
    tasks_from: install
  vars:
    mise_conf_name: python
    mise_tools: "{{ python_tools }}"
    mise_user: "{{ user }}"
```

Each entry in `mise_tools` takes `name`, `version`, and an optional `completions` list of `{command, args}` items. The entry point writes `/etc/mise/conf.d/<mise_conf_name>.toml`, writes a one-line loader (`source <(<command> <args> 2>/dev/null)`) under `/usr/local/share/bash-completion/completions/<command>` for each completion, and installs every missing tool for `mise_user`.

For roles that need custom TOML syntax or completion generators (such as a Rust toolchain with its components), write the `conf.d` file and completions in the calling role and include `install` with only `mise_user`:

```yaml
- name: rustup and the rust toolchain are installed for {{ user }}
  ansible.builtin.include_role:
    name: mise
    tasks_from: install
  vars:
    mise_user: "{{ user }}"
```

`mise install` runs as `mise_user`, from that user's home directory, since mise also reads the configuration of the current directory. `mise install --dry-run-code` decides first, so the task reports a change only when a tool was missing. `meta/argument_specs.yml` describes both entry points and every field of `mise_tools`.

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
