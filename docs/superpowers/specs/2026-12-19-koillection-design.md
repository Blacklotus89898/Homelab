# Koillection: a catalogue of favourites (design)

- **Date:** 2026-12-19
- **Status:** tool picked by the owner 2026-12-19; built on the same pattern as Budget and RomM

## Why

The owner wants one place to note and catalogue favourites like a collector: movies, music and
songs, restaurants, tourist attractions.

**Goals:** any kind of thing, own fields per kind, photos, tags. **Not goals:** automatic lookup, a map, sharing.
**Would be a failure:** a catalogue built over years lost with one disk.

## Approaches

| | Trade-off |
|---|---|
| **A. Koillection (picked)** | any kind, own fields, photos; mostly typed by hand, no map |
| B. Ryot or Yamtrack, plus AdventureLog | look up titles and show a map, but two apps and no restaurants as such |
| C. Own app | lookup, map and catalogue in one; most work. Try A first to learn what is missing |

## Design

- `https://collections.lab.home`, namespace `koillection`: the app, its own Postgres (as in Chat), two
  `local-path` volumes (database, photos).
- **Login at the gateway** (as RomM), then Koillection's account. Release 1.9.1 has no OpenID, it
  serves photos without a login, and the first visitor can create the admin account.
- **Not a read-only root:** the start script writes between the program files. It runs as user 1001
  with one capability, `NET_BIND_SERVICE`, which the web server's file needs to start on any port.
- **Network:** out to DNS, the database and public HTTPS. Private ranges are blocked, because it opens web addresses.
- **Backup:** nightly `pg_dump` and the photos, encrypted with restic on the media share, 14 days, alert after 2.
- Glance gets a bookmark later, together with the budget cards.

## Tested locally (Docker, same users, capabilities and scripts)

- Start, migrations, first account, login, photo upload, restart; the app stops and retries while the database is down.
- Page import with Chromium: 560 MiB peak of 1 GiB.
- Two backups, a wrong password is refused, and a restore into an empty database shows the same item and identical photo.
