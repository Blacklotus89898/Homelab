# Budget: Actual Budget plus Glance cards (design)

- **Date:** 2026-12-19
- **Status:** approved by the owner 2026-12-19; changes found while building are marked *(build)*

## Why

The owner wants to track expenses and keep a wishlist of things to buy, and to *look at* both.
Charts to glance at, not formal reports.

**Goals:** enter expenses quickly; see where the money goes; see how close each wishlist item is;
a budget card and a wishlist card on Glance.

**Not goals:** bank sync, investments (Tulip has those), several users, accounting reports.

**Would be a failure:** amounts of money visible without a login; expense history lost with one disk.

## Approaches

| | Trade-off |
|---|---|
| A. Actual only | nothing to build, but Glance shows only a link |
| **B. Actual + a small summary service (picked by the owner)** | one app holds money and wishlist; one more service to maintain |
| C. Actual + a wishlist in Grove | photos and links, but not tied to the saved money; most work |

## Design

### 1. Actual Budget (`https://budget.lab.home`)

- Image `ghcr.io/actualbudget/actual:26.12.0-alpine`, pinned with its digest. Namespace `budget`.
- One replica, `Recreate`, 1 Gi `local-path` volume at `/data`, UID/GID 1001, the usual hardening.
- Probes on `/health` and the two standard uptime probes. No scrape: `/metrics` is JSON, not
  Prometheus format *(build)*.
- A first start waits until authentik answers. Without a login method, Actual lets the first visitor
  set a server password *(build)*.
- **Login:** Actual's own OpenID login with authentik, and no other method. Not the gateway login
  used by Paste: its redirect breaks Actual's background sync when the session ends, and the
  native phone apps can't follow it. The authentik application is bound to the owner only. The first person to log in becomes
  the server owner, so the owner logs in right after the deploy.
- The client secret is a SealedSecret. The pod needs the lab CA to reach `auth.lab.home`.
- Network policy: in from the gateway, monitoring and the summary service; out to DNS and authentik.

### 2. Wishlist (inside Actual, no code)

A category group named `Wishlist`, one category per item, with the price as its savings goal.
Money assigned to the item fills the bar. Links go in the category's note.

Savings goals are experimental in Actual. If they change, the bars may need a fix; expenses and
balances are not affected.

### 3. Summary service (`budget-glance`, new repo)

- Small Node service using `@actual-app/api`, pinned to **exactly** the server's version. Upgrade
  rule: both versions change in the same PR.
- Syncs on a timer (15 minutes), never on a request, into an `emptyDir`.
- One data endpoint, `GET /glance/summary`, behind a bearer token, plus `/health` and `/metrics`.
  Served on `budget.lab.home/glance/*`.
- Returns, for the current month, each spending category's share of the total in percent, and for
  each `Wishlist` item its name and saved percent (balance / goal). **It never returns amounts.**
- Progress source: `goal` in the budget tables, read with the API's query function, together with
  the category balance. Items without a goal are shown without a bar.
- Shows the time of the last good sync, so old data is visible as old.
- It logs in with an API key for this one budget. Actual has no read-only keys: the key could also
  change the budget, so it stays in a SealedSecret and the service has no code that writes.
- Actual's end-to-end encryption stays off, otherwise this service can't read the budget.

### 4. Backup

- Nightly job: consistent SQLite copy of the server databases plus the budget files, then `restic`
  into `/mnt/smb_storage/budget-backup`, 14 daily copies kept. `restic` replaces `age` *(build)*:
  one official image does encryption, the limit and the restore.
- Encrypted because that folder is on the shared drive. The password is a SealedSecret, and the owner
  keeps it in the password manager.
- This is a different disk but **the same Proxmox host**: it covers a lost worker disk, not a lost
  host. A copy for one service, like Grove's; ADR 0003 (no Velero) stays as it is.
- An alert when the last good copy is older than 2 days. One test restore before this is called done.

### 5. Glance

- Finance page: cards "Budget · this month" and "Wishlist", cached 5 minutes.
- Home page: a status tile for Budget and a bookmark.
- `hosts/glance/deploy.sh` gets a third token file, `~/.budget-glance-token`.
- The owner runs `deploy.sh`, after a diff of the live `glance.yml` against the new one.
- Glance has no login: anyone on the home network sees category names, item names and percentages.

## Order

1. Actual, login, backup. Then the owner adds accounts, some expenses and the first wishlist items.
2. Summary service. It needs an API key that the owner creates in Actual.
3. Glance cards.

## Only the owner can do

- Create the authentik provider and application (steps will be in `services/budget/docs/index.md`).
- Create the folder `budget-backup` on the media share, and save the backup password.
- First login and the API key.
- Merge approval, and running `deploy.sh`.

## Builder's calls

- `budget-glance` is a public repo and image, like MTL-Events: no data or secrets in it, and the
  cluster can pull it without a token.
- Memory limits: Actual 512 Mi, summary service 384 Mi. Check real use after a week.
- The usual lists get an entry: README, overview, scorecard, catalog, uptime-kuma, roadmap.
