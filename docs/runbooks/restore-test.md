# Restore test: prove a backup restores, without touching live data

Every nightly backup (`services/<svc>/backup.yaml`) writes a restic repository to
`/mnt/smb_storage/<svc>-backup` on `k3s-worker-01`. This test restores the latest snapshot
into a throwaway pod, checks it with the app's own tools, and deletes the pod. The
repository is mounted **read-only** and restic runs with `--no-lock`, so the test cannot
change the backup. Live data is not mounted at all.

Run it after changing a backup job, and once a quarter. Record the result in the
service's guide ("Restore tested") and on Homelab #197.

## The pod

One pod per service namespace, because the restic password is that namespace's
`<svc>-backup` Secret. Replace `<svc>`, `<fsgroup>` (the app's data group, from its
`backup.yaml`) and the `check` container (below).

```yaml
apiVersion: v1
kind: Pod
metadata: {name: restore-test, namespace: <svc>}
spec:
  restartPolicy: Never
  nodeName: k3s-worker-01                     # the share is a hostPath on this node
  securityContext: {fsGroup: <fsgroup>}
  initContainers:
    - name: restore
      image: docker.io/restic/restic:0.20.0
      securityContext: {runAsUser: 101000, runAsGroup: <fsgroup>}   # owner of the share
      command: [sh, -c, "restic snapshots --no-lock --host <svc> --latest 1 --compact &&
        restic restore --no-lock --host <svc> latest --target /restore &&
        find /restore -mindepth 1 -exec chmod g+rwX {} +"]
      env:
        - {name: RESTIC_REPOSITORY, value: /backup}
        - {name: RESTIC_PASSWORD_FILE, value: /etc/backup/password}
        - {name: RESTIC_CACHE_DIR, value: /tmp/cache}
      resources: {requests: {cpu: 50m, memory: 64Mi}, limits: {cpu: "1", memory: 512Mi}}
      volumeMounts:
        - {name: repo, mountPath: /backup, readOnly: true}
        - {name: pw, mountPath: /etc/backup}
        - {name: restore, mountPath: /restore}
        - {name: tmp, mountPath: /tmp}
  containers:
    - name: check     # see "Checks"
  volumes:
    - {name: repo, hostPath: {path: /mnt/smb_storage/<svc>-backup, type: Directory}}
    - {name: pw, secret: {secretName: <svc>-backup, defaultMode: 0440}}
    - {name: restore, emptyDir: {}}
    - {name: tmp, emptyDir: {}}
    - {name: work, emptyDir: {}}
```

```bash
kubectl create -f restore-test.yaml
kubectl -n <svc> logs restore-test -c restore    # snapshot date, files restored
kubectl -n <svc> logs restore-test -c check      # the check below
kubectl -n <svc> delete pod restore-test
```

`chmod` on `/restore` itself fails (the emptyDir root is not restic's); that is why the
command changes only what is inside it. Restic 0.20 restores a file to
`<target>/<name>` (for example `/restore/warden.db`), not under its original path.

## Checks

Compare each result with the live app (read-only `kubectl exec`).

| Service | `check` container | Pass when |
|---|---|---|
| warden | its own image, `command: [/warden, -db, /restore/warden.db, -snapshot, /work/check.db]`, `runAsUser: 65532`, mounts `restore` and `work` | `snapshot written … events=N`: the snapshot runs `integrity_check` and counts events |
| budget | the Actual image, `node` opening every `*.sqlite` under `/restore` with `better-sqlite3` (`createRequire('/app/app.js')`): `integrity_check`, rows in `files` and `users` | integrity `ok`; same budget file names and sizes as live `/data/user-files` |
| koillection | `postgres:17-alpine`: `pg_restore --list /restore/database/koillection.dump \| grep -c 'TABLE DATA'`, files under `/restore/uploads` | the dump lists cleanly; uploads count matches live |
| grove | its own image with `-snapshot`, like warden | counts match live |
| chat | `pg_restore --list` on the dump; media folder size | dump lists cleanly |
| luanti | `sqlite3 … 'pragma integrity_check'` on each world database | all `ok` |
| romm | list the saves | same save files as live |

## Results

| Date | Service | Snapshot | Result |
|---|---|---|---|
| 2026-12-23 | grove | latest | counts match live (27 check-ins, 3 workouts) |
| 2026-12-23 | chat | latest | dump lists 177 TABLE DATA entries; media 1.0 MiB |
| 2026-12-23 | luanti | latest | auth, map, mod_storage, players: integrity ok |
| 2026-12-23 | romm | latest | 8 save files |
| 2026-12-24 | warden | 1a28ea4b (14:36 UTC) | 5.9 MiB restored; integrity ok; events=1709, the count at backup time |
| 2026-12-24 | budget | 03bd03b0 (12:47 UTC) | both sqlite files integrity ok; files=1 users=2 and budget blob 27,460 bytes, same as live |
| 2026-12-24 | koillection | 28163b71 (13:17 UTC) | dump lists 29 TABLE DATA entries; 0 uploads, same as live |
