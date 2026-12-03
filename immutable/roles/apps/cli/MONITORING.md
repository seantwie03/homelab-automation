# cli Role - Monitoring

## Release Builds

```sh
ls -l /usr/local/bin/{gh,nvim,vim,tree-sitter,asciinema,agg,yazi,ya,pyroclear}
nvim --version | head -1
ls /usr/local/lib/*/
```

Expected: each command links through `/usr/local/lib/<tool>/current`, which points to the version `cli_pinned_tools` in `vars/main.yml` pins, and runs. The `pinned_install` role's MONITORING checks the current links, the old versions it keeps, and dangling links.

```sh
ls -l /usr/local/share/bash-completion/completions/ /etc/bash_completion.d/fzf
bash -ic '_comp_load gh && complete -p gh; complete -p ssh'
```

Expected: a completion for every command in `cli_pinned_tools`' `completions`, `complete -p gh` names `__start_gh`, and `ssh` completes through `_fzf_complete_ssh`, fzf's `**` trigger. `/etc/bash_completion.d/fzf` is a regular file from the image's fzf package.

## Packaged Tools

```sh
command -v fd bat rg fzf
```

Expected: `/usr/bin/fd`, `/usr/bin/bat`, `/usr/bin/rg`, and `/usr/bin/fzf`, from the image's packages.

## Locate Database Timer

```sh
systemctl status plocate-updatedb.timer --no-pager
systemctl list-timers plocate-updatedb.timer --all
systemctl show plocate-updatedb.service -p Result -p ExecMainStatus
journalctl -u plocate-updatedb.service --since '8 days ago' --no-pager
```

The timer should be enabled and active, and its latest service result should be
successful. The oneshot service is normally inactive between runs.

## Database And Exclusions

```sh
ls -lh /var/lib/plocate/plocate.db
grep -E '^(PRUNEFS|PRUNEPATHS)' /etc/updatedb.conf
command -v updatedb
sed -n '1,120p' /usr/local/bin/updatedb
systemctl cat plocate-updatedb.service
locate .git | grep '/\.git/'
```

The database should exist. The Fedora-managed configuration should exclude `/proc`. `/usr/local/bin/updatedb` should be selected for interactive commands, and both it and the service should apply the directory names and the application and container-storage paths listed in `prunenames` and `prunepaths` in `/usr/local/bin/updatedb`, and bind-mount pruning. The final command should return no paths beneath a `.git` directory; the `.git` directory itself remains indexed by design.

These exclusions prevent indexing VCS, IDE, dependency, build, test-cache, and
container-storage directories; unnecessary traversal of Btrfs snapshots; and
SELinux denials from procfs. `/etc/updatedb.conf` is deliberately left
unmodified so RPM updates do not create `updatedb.conf.rpmnew` files.
