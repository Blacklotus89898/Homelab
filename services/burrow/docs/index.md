# burrow

The arcade: own browser games behind one address, one password and one name. After joining
you choose a game. Up to 8 people in total.

- **Burrow:** dig and build together in one saved world.
- **Short Fuse:** bombs and blocks, 4 in a round. Bots fill the free places. Nothing is saved.

Source: [Blacklotus89898/Burrow](https://github.com/Blacklotus89898/Burrow).

## Join

| Who | Address |
|---|---|
| You, at home or over WireGuard | <https://burrow.lab.home> |
| Friends over WireGuard | `http://192.168.0.108:30010` (type `http://`; there is no `https` here) |

Choose a name and enter the join password. It is the same for everybody. To see it:

```bash
kubectl -n burrow get secret burrow-password -o jsonpath='{.data.PASSWORD}' | base64 -d
```

A name belongs to the browser that used it first. The two addresses count as two
browsers, so stay with one of them. It needs a keyboard and a mouse.

## Access

- There is no authentik login: the join password is the only lock.
- After 5 wrong passwords, that address waits one minute. Everybody who comes through the
  gateway shares one address, so they wait together. The same can happen to friends if the
  WireGuard container hides their addresses.
- **A friend's WireGuard profile needs a firewall rule on the WireGuard container** that
  allows only `192.168.0.108`, TCP `30010` (and UDP `30000` for Luanti). `AllowedIPs` in
  their profile is not a limit, since they can edit it.
- Friends' traffic is plain HTTP. WireGuard encrypts it as far as the home network.
- The game cannot open connections to anything (`networkpolicy.yaml`).

## Help a player

**They lost their browser data, so their name is "taken".** Ask them to close the game page,
then free the name. Their Burrow position and items stay.

```bash
kubectl -n burrow exec deploy/burrow -- /nodejs/bin/node /app/release-name.mjs <name>
kubectl -n burrow logs deploy/burrow --tail 5    # "released <name>"
```

## Operations

```bash
kubectl -n argocd get app burrow        # Synced / Healthy
kubectl -n burrow logs deploy/burrow    # joins, refusals, save errors
```

- **Saving:** every 30 s while somebody plays Burrow, and at a normal stop. A crash loses at most
  about 30 s.
- **There is no backup.** The 5 hourly copies are on the same disk as the world. They help
  against a damaged file, not against a lost disk.
- **Upgrade:** a push to `main` in the Burrow repo builds
  `ghcr.io/blacklotus89898/burrow:<commit-sha>`. Check that CI is green for that commit,
  then set the SHA in `deployment.yaml` in a PR. Players reconnect by themselves.
- **Files in `/data`:** `world.burrow`, the hourly copies, `names.json` (who owns which name,
  for all games) and `world-before-arcade.burrow` (the world from before 2026-12-16; keep it).
- **Going back** to an image from before the arcade works: the world format is the same. Do
  not release names while the old image runs.
- **A game says "Closed after a fault":** the other game goes on. The server restarts by
  itself when nobody plays. The log has the reason.
- **`names.json` is damaged:** the start stops and the log says so. Move the file away as in
  the restore steps below. Names of Burrow players come back from the world.
- **Change the password:** seal a new `PASSWORD` into `sealed-password.yaml`
  (`docs/guides/onboarding-a-service.md`, step 3). In the same PR, add or change an
  annotation in the pod template of `deployment.yaml`: the game reads the password only at
  its start.

### Restore an hourly copy

A damaged world stops the start, and the log says so. The file is never replaced by itself.

1. In a PR, set `replicas: 0` in `deployment.yaml`, merge, and wait until the pod is gone.
   Otherwise the game saves over the restored file.
2. Start a one-time pod on the volume, list the copies, and choose one:

    ```bash
    kubectl -n burrow run restore --restart=Never --image=busybox:1.37 --overrides='{"spec":{"securityContext":{"runAsUser":65532,"runAsGroup":65532,"fsGroup":65532},"containers":[{"name":"restore","image":"busybox:1.37","command":["sleep","3600"],"volumeMounts":[{"name":"data","mountPath":"/data"}]}],"volumes":[{"name":"data","persistentVolumeClaim":{"claimName":"burrow-data"}}]}}'
    kubectl -n burrow exec restore -- ls -l /data
    kubectl -n burrow exec restore -- cp /data/world.burrow /data/damaged.keep
    kubectl -n burrow exec restore -- cp /data/<copy> /data/world.burrow
    kubectl -n burrow delete pod restore
    ```

3. Set `replicas: 1` again in a PR.

## Metrics

`burrow_players` (everybody on the server), `arcade_people{game="..."}`, `burrow_step_seconds_max` (since the last read; the games need under
0.05), `burrow_last_save_timestamp_seconds`, `burrow_save_failures_total`.
Alerts: `BurrowSaveFailed`, `BurrowNotSaving`, and the shared front-door alerts.
