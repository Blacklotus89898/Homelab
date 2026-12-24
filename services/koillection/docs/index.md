# koillection

A catalogue of favourites, such as movies, music, restaurants and places to visit:
<https://collections.lab.blacklotus89898.ca>, on the home network or over WireGuard only. It is
[Koillection](https://github.com/koillection/koillection/wiki) with a Postgres database.

## Use it

- **Collections:** one per kind (Movies, Songs, Restaurants, Attractions). A collection can hold others.
- **Templates:** make one per kind with its own fields, for example *director, year, rating* or
  *city, cuisine, rating, link*, and set it as the collection's default item template.
- **Items:** a name, a photo, the template's fields and tags. Tags work across collections
  (*Montréal*, *with friends*).
- **Less typing:** a *scraper* fills fields and the photo from a web page, after you tell it once
  where to look on that site. Wikipedia works. IMDb refuses it (tested 2026-12-19). CSV import is there too.
- There is no map and no automatic search for a title.
- Uploads: 20 MB per file. Koillection allows 512 MB per user; an admin can change it, but the
  photos are on the worker's small disk.

## Login

| Path | Who gets in |
|---|---|
| `/robots.txt` | anyone on the LAN or WireGuard (uptime probe) |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |
| everything else | authentik login (`koillection-login`, `platform/gateways/authz.yaml`), then the Koillection account |

Two logins, because release 1.9.1 can't sign in with authentik itself. The wiki already describes
it (OpenID), so a later release can replace the second login. Tick **Remember me** to stay signed in for a month.

The gateway login is needed: Koillection serves the photos without any login. Leave **metrics** off in
its admin page; nothing here reads them.

Koillection can reach the internet (HTTPS, to read web pages) but not the home network or other
services (`networkpolicy.yaml`).

## Setup (once)

Do steps 1 to 4 **before** the first deploy.

1. authentik → Applications → Providers → Create → **Proxy Provider**: name `koillection`,
   authorization flow *implicit consent*, **Forward auth (single application)**, external host
   `https://collections.lab.blacklotus89898.ca`, token validity `days=30`. Leave **Unauthenticated Paths** empty.
2. Applications → Create: name and slug `koillection`, provider `koillection`. Bindings: your user only.
3. Outposts → **authentik Embedded Outpost** → edit → add `koillection`, keep the others selected.
4. Media share: create the folder `koillection-backup`. Save the content of
   `~/.koillection-backup-password` in the password manager: without it the copies can't be opened.
5. Right after the deploy, open the page and create the account. The first account is the admin.
6. Delete the password file from the PC.

## Backup

Every night at 08:17 UTC, `backup.yaml` stores the database and the photos encrypted with
[restic](https://restic.readthedocs.io) in `koillection-backup` on the media share. It keeps 14 days.
`KoillectionBackupOld` alerts after 2 days without a good copy. It is a different disk but
**the same Proxmox host**: a lost host takes both.

```bash
kubectl -n koillection create job --from=cronjob/koillection-backup backup-now   # a copy right now
kubectl -n koillection logs job/backup-now --all-containers
```

**Restore** to a folder on a PC (Docker, the share, and the password from the password manager):

```bash
docker run --rm -it -v <share>/koillection-backup:/backup -v "$PWD/restore:/out" \
  restic/restic:0.20.0 -r /backup restore latest --target /out
```

The result has `database/koillection.dump` and `uploads`. To put them back, stop the app through git
(`replicas: 0`), then replace the database, copy `uploads` into the `koillection-uploads` volume as
user 1001, and start the app again:

```bash
kubectl -n koillection exec -i deploy/koillection-db -- \
  pg_restore -U koillection -d koillection --clean --if-exists --exit-on-error < restore/database/koillection.dump
```

**Restore tested** 2026-12-24 in a throwaway pod (the dump lists 29 tables cleanly; uploads match live). To repeat it without touching live data:
[restore test runbook](https://github.com/Blacklotus89898/Homelab/blob/main/docs/runbooks/restore-test.md).

## Operations

```bash
kubectl -n argocd get app koillection      # Synced / Healthy
kubectl -n koillection get pods,pvc,cronjob
kubectl -n koillection logs deploy/koillection
```

- **Upgrade:** run `backup-now` first, every time. The new version changes the database when it
  starts, and an older version can't read it afterwards. Read the
  [changelog](https://github.com/koillection/koillection/blob/master/CHANGELOG.md), then set the new
  tag and digest in `deployment.yaml`.
- **Postgres:** the same image is in `postgres.yaml` and `backup.yaml`. Change both in one PR.
