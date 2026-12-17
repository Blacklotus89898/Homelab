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

- **There is no automatic backup.** The world and accounts are on the worker's disk, and a
  power cut can damage them (`sqlite_synchronous = 0` in `configmap.yaml`: without it, every
  save stopped the game). Make a copy now and then, when nobody is playing (in Git Bash;
  about 17 MB after the first evening). It holds the players' password hashes: keep it private.

    ```bash
    kubectl -n luanti exec deploy/luanti -c luanti -- \
      tar -C /var/lib/minetest -czf - world > luanti-world-$(date +%F).tar.gz
    ```

- **Change a setting:** edit `configmap.yaml` and bump `homelab/config-rev` in
  `deployment.yaml`. The restart disconnects players.
- **Upgrade the server:** set the new tag and digest in `deployment.yaml`.
- **Upgrade VoxeLibre:** set the new `URL` and `SHA256` there. A newer version can change
  the world, so going back may not work.
