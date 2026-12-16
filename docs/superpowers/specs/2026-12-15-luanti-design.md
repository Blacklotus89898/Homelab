# Luanti: multiplayer building and survival

Status: approved 2026-12-15.

## Intent

A game server to play on with a friend, who connects over WireGuard.

## Goals and non-goals

- VoxeLibre in survival, with fighting between players, up to 8 players.
- Reachable from the home network and WireGuard. Nothing new is opened on the router.
- Not in scope: backups (standing decision 2026-09-29), a public server, Xonotic (maybe later).

## Approaches

1. **Official image, game installed by an init container (picked).** Nothing to build.
   The game is pinned by URL and SHA-256 and downloaded once per version.
2. Own image with the game inside: a build and a repository to maintain.
3. Own VM: better isolation, but one more system to update.

## Design

- `ghcr.io/luanti-org/luanti:5.18.1` by digest, VoxeLibre 0.92.4, UID 30000, read-only
  root, no capabilities, at most 2 GB of memory.
- UDP NodePort 30000 with `externalTrafficPolicy: Local`: players use
  `luanti.lab.home:30000`. The Istio gateway and authentik only handle web traffic.
- Luanti's own accounts. Empty passwords are refused. Admin: `blacklotus`.
- NetworkPolicy: game port from private addresses only. Out: DNS and public HTTPS.
- 5 GB volume on the worker. Uptime check and scrape on `/metrics`.

## Friend's access

A firewall rule on the WireGuard container (CT 109) limits the friend's address to
`192.168.0.108`, UDP 30000. It must be in place before the friend gets a profile.

## Tested locally (Docker, same limits as the cluster)

Game install and second run, server start (about 250 MB with no players), UDP handshake,
clean stop, same world after a restart. Not tested: a real player, play on the worker's
slow disk, the NetworkPolicy and the WireGuard path.
