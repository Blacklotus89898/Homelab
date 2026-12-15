# Paste: quick sharing between devices

Status: draft 2, waiting for approval. Draft 1 (MicroBin) was approved and built
on 2026-12-15, then dropped after review, before any deploy.

## Intent

Move debug commands, code snippets and the odd file between laptop, phone,
desktop and servers. Put it in on one device, pick it up on another.

## Goals

- Add text or files at `https://paste.lab.home`, find them at the top of the
  list on any other device, copy or download with one tap.
- `curl` a paste on a server that has no saved login.
- Old pastes delete themselves.

**Non-goals:** folder sync and large files (Nextcloud), public sharing, backups,
several users, editing, syntax highlighting, passwords on single pastes.

**Failure even if it works:** it fills the worker disk, loses an upload without
saying so, or shows debug output to others on the network.

## Approaches

| Option | Trade-off |
|---|---|
| **Own small Go service (chosen by the user)** | Does only what is needed and allows open links safely. Ours to maintain. |
| MicroBin 2.1.4 | First choice. Loses its list after a restart (columns read in the wrong order), deletes uploads in progress, 16-bit IDs, ZIP download held in memory. |
| MicroBin 2.1.0 | Locks the whole app during an upload; long non-ASCII text can break it until a restart. |
| PairDrop | Nothing to pick up later: both devices must be open. |
| rustypaste | Poor on a phone. |

## What you see

```
+--------------------------------------------+
| Paste                                      |
| [ type or paste here...                  ] |
| [ + Files ]  Keep: [1 day v]      [ Save ] |
|--------------------------------------------|
| kubectl -n paste logs deploy/pas...  2 min |
|   [Copy] [Copy link] [Delete]              |
| screenshot.png  1.2 MB              1 hour |
|   [Download] [Copy link] [Delete]          |
+--------------------------------------------+
```

One page, phone first, light and dark. Files can also be dropped or pasted from
the clipboard. A progress bar shows during upload, and an error stays visible.

## Design

- **Code:** new repo `Blacklotus89898/Paste`, Go standard library only, one
  embedded HTML page without a build step. Image and CI as in Grove.
- **Storage:** one folder per paste on the volume, `meta.json` plus its files,
  no database. An upload is written to a temporary folder and renamed when
  complete, so a paste is either whole or absent. Leftovers are removed at start.
- **IDs:** 128 random bits, so a link cannot be guessed.
- **Limits:** kept 1 hour, 1 day (default) or 1 week. 256 MB per paste, text and
  files together. 4 GB in total: a paste that does not fit is refused with a
  clear message. Files are streamed, never held in memory.
- **Expiry:** checked on every read, and a timer deletes expired pastes every
  minute. It never touches uploads in progress.
- **Access:**

| Path | Who |
|---|---|
| `/raw/<id>`, `/raw/<id>/<file>` (read only) | anyone on the LAN or WireGuard who has the link |
| `/health`, `/metrics` | LAN; counts only, no content |
| page, list, create, delete | authentik login at the gateway |

- **Terminal:** `curl https://paste.lab.home/raw/<id>` needs no login. Sending
  from a terminal does: `curl -n -F file=@app.log https://paste.lab.home/api/pastes`
  with an authentik app password in `~/.netrc`. It prints the link.
- **Browser safety:** text is always served as plain text and files as
  downloads, so a saved HTML file cannot run on the site. Create and delete
  refuse requests that come from other sites.
- **Cluster:** as built for draft 1 (golden path, non-root, read-only root, 5Gi
  volume, Glance link), with our image. Ingress only from the gateway,
  blackbox-exporter and vmagent. No egress. No cleanup job.
- **Order:** the gateway login is merged and checked before the service.

## User steps

1. Authentik: the `paste` provider (header authentication on), application and
   embedded outpost entry. An app password only for sending from a terminal.
2. Set the new image package to public, once.

## Done when

- Text and a file go laptop to phone and back, over Wi-Fi and WireGuard.
- `curl` without login returns a paste by its link; the page, list, create and
  delete do not work without login, including through path tricks.
- A 250 MB upload succeeds while other pastes are added and opened; 300 MB is
  refused; a cancelled upload leaves nothing behind.
- After a restart, the list and every file are unchanged.
- An expired paste is gone from the list, its link and the disk.

## Builder's calls

- Text and file names in any language, and several files per paste, must work.
- The app has no login check of its own (Grove has one): the gateway policy and
  the NetworkPolicy carry it. It would need a signing key and outbound access.
- Repo private and image public, like Grove.
- Sizes, metrics names, wording and styling.
