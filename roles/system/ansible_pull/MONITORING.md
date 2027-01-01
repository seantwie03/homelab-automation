# ansible_pull Role - Monitoring

## Timer

`ansible-pull.timer` runs daily at 03:00 with up to 10 minutes of random delay. It is persistent, so a missed run starts after the next boot or wake. Starting the timer does not start a run by itself.

```sh
systemctl status ansible-pull.timer --no-pager
systemctl list-timers ansible-pull.timer --all
systemctl show ansible-pull.timer -p Requires
```

Expected:

- The timer is enabled and active.
- The last and next trigger are consistent with the configured daily schedule.
- `Requires` does not list `ansible-pull.service`. If it does, every boot starts a run, even when that day's run already succeeded.

## Sleep Lock

The service blocks suspend for the length of a run. During a run, check the lock:

```sh
systemd-inhibit --list --no-pager
```

Expected:

- While `ansible-pull.service` is active, the list includes `ansible-pull` with `sleep` under `WHAT` and `block` under `MODE`.
- When no run is active, `ansible-pull` is absent.

A run that fails on a DNS or download error may have been frozen by suspend, for example by closing a laptop lid, which ignores the lock. Look for a suspend between the run's start and its failure:

```sh
journalctl -b -u ansible-pull.service -u systemd-suspend.service --no-pager
```

## Last Run

Find the newest Ansible Pull log:

```sh
ls -t /var/log/ansible-pull/ansible-pull-*.log | head -1
```

Open the newest log summary:

```sh
h logs
```

The first `less` buffer shows the totals, and the names of the changed and failed tasks. It includes runs of `h apply`, whose logs start with `apply-`, and of the capability tests. Press `:n` in `less` to move to the full log. The play recap should look like:

```text
localhost : ok=NNN changed=N unreachable=0 failed=0 skipped=NN ...
```

Expected:

- `failed=0` and `unreachable=0`.
- A nonzero `changed` count is normal after configuration changes.
- A second run with no intervening changes should normally report `changed=0`.
- `Local modifications exist`, followed by a list of files, means that the run was skipped because of files that are not committed. `!!` marks those that Git ignores. This is normal for a night or two while someone works on the repository.
- A missing recap means the run ended before Ansible completed. Read the entire log and inspect the service journal.

The `.jsonl` report beside each log has the details of each task. To list what failed, with the errors:

```sh
report=$(ls -t /var/log/ansible-pull/ansible-pull-*.jsonl | head -1)
jq 'select(.status == "failed") | {task, item, msg: .result.msg, stderr: .result.stderr}' "$report"
tail -n 1 "$report"
```

Expected:

- The last line has `"status": "totals"`. A report without it is from a run that stopped before it finished.
- Nothing is listed, or only failures that a `rescue` section handled, if `failed` is 0 in the totals.
- Each log of the service has a report. One without it failed before its first task, such as when the download failed.

```sh
systemctl show ansible-pull.service \
    -p Result -p ExecMainCode -p ExecMainStatus
journalctl -u ansible-pull.service --since '2 days ago' --no-pager
```

## Snapper Pre/Post Snapshots

```sh
snapper -c root list | grep ansible-pull
```

Recent completed runs should have a `Before ansible-pull` pre snapshot and a
matching `After ansible-pull` post snapshot. Both should use the `number`
cleanup algorithm.

Older unmatched snapshots or rows using `timeline` may reflect historical
configuration bugs. Report them as historical unless the problem recurs on
recent runs. A new unmatched pre snapshot can indicate an interrupted run or a
failed post-snapshot command.

## Logs

```sh
ls -lh /var/log/ansible-pull
cat /etc/tmpfiles.d/ansible-pull.conf
systemctl list-timers systemd-tmpfiles-clean.timer
find /var/log/ansible-pull -type f -mtime +32
```

Expected:

- `/var/log/ansible-pull` is owned by `root:wheel` with mode `0775` so
  unprivileged health checks can list available logs.
- `find` lists nothing: `systemd-tmpfiles-clean.timer` runs daily, and deletes logs and reports 30 days after they were last written.

Missing logs after a successful timer activation are unexpected.

## Capability Tests

`h test` checks what the user can do on this host. Nothing runs it on a schedule. Read the newest log of a full run, and do not run the tests yourself, since they test the account that starts them:

```sh
ls -t /var/log/ansible-pull/capability-tests-2*.log | head -1
```

Expected:

- The last line says how many tests passed, and none failed. Report each `FAILED` line with the log's date. The failure's command and output are above it.
- `SKIPPED` lines give their reason, and are not failures.
- No log, or an old one, is not a problem. An old failure may be fixed since: check whether the host changed after it.
