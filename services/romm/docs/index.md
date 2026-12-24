# romm

Retro games in the browser: <https://games.lab.blacklotus89898.ca>, on the home network or over
WireGuard only. It is [RomM](https://docs.romm.app) with a MariaDB database.

## Add a game

Either way works:

- **Upload** it in RomM.
- **Copy** it to the media share as `games/roms/<console>/<file>`, for example
  `games/roms/snes/game.sfc`. It shows up after the nightly scan (03:00 UTC), or
  at once with **Scan** in RomM. Folder names:
  [supported platforms](https://docs.romm.app/latest/platforms/supported-platforms/).

Some consoles, such as PlayStation, also need BIOS files in `games/bios/<console>/`.
Cartridge consoles (NES, SNES, Game Boy, Mega Drive) need none.

## Saves

Saves and save states are on the server, so you can continue on another device.
Use **Save state** in the player before you close the page.

**Backup:** every night at 09:47 UTC, `backup.yaml` stores each user's **saves**
(`assets/users/*/saves`) encrypted with restic in `romm-backup` on the media share: 14 daily,
8 weekly, 6 monthly copies. Save states, screenshots and the database are not copied (owner's
choice, 2026-12-23); games are on the media disk already. `RommBackupOld` alerts after 2 days
without a good copy. Same Proxmox host: a lost host takes both.

```bash
kubectl -n romm create job --from=cronjob/romm-backup backup-now   # a copy right now
kubectl -n romm logs job/backup-now --all-containers
```

**Restore** to a folder on a PC (Docker, the share, and the password from the password manager):

```bash
docker run --rm -it -v <share>/romm-backup:/backup -v "$PWD/restore:/out" \
  restic/restic:0.20.0 -r /backup restore latest --target /out
```

The result is one folder per user with `saves/<platform>/...`. Upload a save again from the game's page in RomM.

## iPhone

The emulator has an open bug: on some iPhones, Safari reloads the page after about a
minute (EmulatorJS #1143, #1220). An iPhone on iOS 18.1.1 played 100 seconds without
it on 2026-12-15. An iOS update can change this. Save often on the phone.

## Login

| Path | Who gets in |
|---|---|
| `/apple-touch-icon.png` | anyone on the LAN or WireGuard (uptime probe) |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |
| everything else | authentik login (`romm-login`, `platform/gateways/authz.yaml`), then the RomM account |

Use it in a browser only: RomM's phone and handheld apps can't pass the authentik login.

RomM can reach the internet (covers) but not the home network or other services
(`networkpolicy.yaml`). Covers come from Hasheous, which receives game file hashes.

## Setup (once)

1. Media share: create the folder `games` with `roms` and `bios` in it. Without
   `games` the pod waits in `ContainerCreating`.
2. authentik → Providers → Create → **Proxy Provider**: name `romm`, **Forward auth
   (single application)**, external host `https://games.lab.blacklotus89898.ca`, token validity
   `days=30`. Leave **Unauthenticated Paths** empty.
3. Applications → Create: name and slug `romm`, provider `romm`. Bindings: your user only.
4. Outposts → **authentik Embedded Outpost** → edit → add `romm`.
5. Open the page and create the RomM admin account right away: until it exists,
   anyone past the authentik login can create it.

## Operations

```bash
kubectl -n argocd get app romm          # Synced / Healthy
kubectl -n romm get pods,pvc
kubectl -n romm logs deploy/romm
```

- **Upgrade:** read the [release notes](https://github.com/rommapp/romm/releases), then
  set the new tag and digest in `deployment.yaml` in a PR. Do it at least monthly:
  RomM had several serious security fixes in 2026. Migrations run at start and the
  database has no backup, so going back to an older version may not work.
- **Errors after sign-in, or signed out at every restart:** look for `MISCONF` in the
  log. The cache folder (`/redis-data`) is then not writable.
- **Upload temp files** are in `games/.romm-tmp` on the media share. RomM cleans it.
