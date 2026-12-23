# luanti

A [Luanti](https://www.luanti.org) server running VoxeLibre, a Minecraft-like survival
game. Up to 8 players, on the home network or over WireGuard only.

## Join

1. Install the [Luanti app](https://www.luanti.org/downloads/) (PC or Android), ideally
   the server's version: 5.18.1.
2. **Join Game** → address `luanti.lab.home`, port `30000`. Without the home DNS, use
   `192.168.0.108`.
3. Choose a name and a password, then **Register**. The password can't be empty.

Players can fight each other. Bows and crossbows are in the game.

**Register `blacklotus` first.** That name is the admin (`name` in `configmap.yaml`), and
whoever registers it first gets it.

## Access

Game traffic is UDP, so it skips the Istio gateway and authentik. Anyone who can reach
`192.168.0.108:30000` can register. A friend's WireGuard profile needs a firewall rule on
the WireGuard container that allows only that address and port: `AllowedIPs` in their
profile is not a limit, since they can edit it.

The server can reach the internet over HTTPS (game download) but not the home network or
other services (`networkpolicy.yaml`).

## Operations

```bash
kubectl -n argocd get app luanti        # Synced / Healthy
kubectl -n luanti logs deploy/luanti    # joins, chat, errors
```

**Lag:** the Grafana dashboard "Luanti" shows it next to saving, disk, mobs and CPU. The alert
`LuantiLagging` goes to Warden and ntfy when players have had lag for about 5 minutes.

In the game, the admin can type `/ban <name>`, `/kick <name>` and `/help all`.

- **Backup:** every night at 09:27 UTC, `backup.yaml` copies the world (each `.sqlite` through
  SQLite's online backup, checked) and stores it encrypted with restic in `luanti-backup` on
  the media share: 14 daily, 8 weekly, 6 monthly copies. `LuantiBackupOld` alerts after 2 days
  without a good copy. Same Proxmox host: a lost host takes both. A power cut can still damage
  the live world (`sqlite_synchronous = 0` in `configmap.yaml`: without it, every save stopped
  the game); then restore last night's copy. It holds the players' password hashes.

  ```bash
  kubectl -n luanti create job --from=cronjob/luanti-backup backup-now   # a copy right now
  kubectl -n luanti logs job/backup-now --all-containers
  ```

  **Restore** to a folder on a PC (Docker, the share, and the password from the password manager):

  ```bash
  docker run --rm -it -v <share>/luanti-backup:/backup -v "$PWD/restore:/out" \
    restic/restic:0.20.0 -r /backup restore latest --target /out
  ```

  The result is the `world` folder. To put it back: stop the server through git (`replicas: 0`), replace
  `/var/lib/minetest/world` in the volume as user 30000, start it again.

  A quick copy by hand, when nobody is playing (in Git Bash):

    ```bash
    kubectl -n luanti exec deploy/luanti -c luanti -- \
      tar -C /var/lib/minetest -czf - world > luanti-world-$(date +%F).tar.gz
    ```

- **Change a setting:** edit `configmap.yaml` and bump `homelab/config-rev` in
  `deployment.yaml`. The restart disconnects players.
- **Upgrade the server:** set the new tag and digest in `deployment.yaml`.
- **Upgrade VoxeLibre:** set the new `URL` and `SHA256` there. A newer version can change
  the world, so going back may not work.
