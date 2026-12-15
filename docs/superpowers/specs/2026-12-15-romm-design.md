# RomM: retro games in the browser

Status: approved 2026-12-15. Changes since then are listed at the end.

## Intent

Play retro games in the browser at `https://games.lab.home`, on the laptop or
desktop and on the phone (over WireGuard when away). One player.

## Goals

- Start a cartridge-era game (NES, SNES, Game Boy, Mega Drive) in two taps.
- Saves are on the server: stop on the laptop, continue on the phone.
- Adding a game is copying a file to the media share, or uploading it in RomM.
- Nothing is reachable without the authentik login, except a health check.

## Non-goals

Multiplayer, other users, internet exposure, backups (standing decision
2026-09-29), PC or console streaming. No games are supplied: the user adds them.

## Approaches

| | Trade-off |
|---|---|
| **A. RomM (picked by the user)** | Library, covers and server-side saves exist already. Needs a database; large image; emulator is EmulatorJS |
| B. Own page with another emulator library | Tiny, and could avoid the iPhone problem below. Saves and library would be ours to build |

## Known risk: iPhone

EmulatorJS has an open bug where Safari on some iPhones reloads the page after
45 to 90 seconds (EmulatorJS #1143, #1220; RomM #3058 closed as not fixable).
Computers and Android are not affected. The phone test is therefore the first
acceptance check. If it fails, RomM stays for the computers and B is reconsidered
for the phone.

## Design

- **App:** RomM 5.5.2, full image (emulators inside, none loaded from a CDN),
  pinned by digest. One pod, `Recreate`, internal Valkey. `enableServiceLinks: false`.
- **Database:** MariaDB 11 LTS in the same namespace, reachable only from RomM.
- **Storage:**
  - games and BIOS files: `/mnt/smb_storage/games` (4.5 TB media disk, hostPath
    type `Directory`, so a missing mount stops the pod instead of filling the
    worker's disk)
  - saves, covers, config and database: `local-path` volumes on the worker
- **Login:** authentik at the gateway on every path (`romm-login`), like Paste,
  because RomM had several serious holes this year, some usable without login.
  Only one static icon is open, for the uptime probe. RomM also needs its own
  account: one sign-in per device. Single sign-on can replace it later.
- **Network:** in: gateway and blackbox-exporter only. Out: DNS, the database and
  the public internet (covers); private addresses are blocked, which limits the
  server-side request holes RomM has had.
- **Covers:** Hasheous, which needs no account. It sends game file hashes out.
- **Secrets:** generated, stored as SealedSecrets.
- **Also:** uptime probes, Backstage entry, docs, Glance link, decision log.

## Limits

The worker has 10.3 GB free of 54.8, and alerts start below 15% (8.2 GB). RomM
and MariaDB images should take roughly 2 GB (estimate), which lands close to
that line (evictions start much later, at 2%), and Paste may use up to 4 GB. Growing the worker's disk by about
20 GB first is recommended. It is a Proxmox step, so the user does it.

## Order

1. Login PR, then authentik set up by the user.
2. The user creates `games/roms/<console>/` on the media share.
3. Service PR.
4. Checks: login on every path, then one game on the laptop, then 5 minutes on
   the phone, then a save carried between the two.

## Left to the builder

Resource limits, volume sizes, probe timings, exact security context (RomM runs
as UID 1000 and is checked against a read-only root).

## Changes after approval

- `/api/heartbeat` is not open: it shows the RomM version and configuration.
  The uptime probe through the gateway reads `/apple-touch-icon.png` instead, and
  the one inside the cluster still reads the heartbeat.
- RomM runs as UID 101000, the owner of the media share, so uploads work without
  changing the share's permissions (proved locally, with a read-only root).
- Upload temp files go to `games/.romm-tmp` on the media disk: by default one big
  upload could fill the worker's disk.
- RomM's cache is on the data volume, not temporary: it holds the sign-ins.
- Phone test: iPhone, iOS 18.1.1, 100 seconds of play with no reload recorded
  (others crash after 45 to 90). The longer test happens on the real service.
