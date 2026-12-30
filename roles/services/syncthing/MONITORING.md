# syncthing Role - Monitoring

Run these as the user Syncthing runs as.

```sh
systemctl --user status syncthing.service --no-pager
journalctl --user -u syncthing.service --since '2 days ago' -p warning --no-pager
syncthing cli show connections
syncthing cli errors show
find FOLDER -name '*.sync-conflict-*'
cat FOLDER/.stignore
```

`FOLDER` is each folder in `syncthing_folders`.

Expected:

- The service is enabled and active.
- `connections` lists the always-on server as connected when the host is online. Phones and workstations that are off are not a failure.
- There are no errors, and `find` prints nothing. A conflict copy needs merging by hand, as the README describes.
- `.stignore` lists `syncthing_ignore_patterns`.

## Hardening

```sh
systemctl --user show syncthing.service -p TemporaryFileSystem -p BindPaths
for option in global-ann-enabled relays-enabled natenabled crenabled; do
    echo "$option $(syncthing cli config options "$option" get)"
done
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8384/rest/config
grep -c '<password>' ~/.local/state/syncthing/config.xml
```

Expected: `BindPaths` lists only Syncthing's state and the folders in `syncthing_folders`. Every option is `false`. `curl` prints `403`, and `grep` prints `1`; `0` means that the web interface has no password.
