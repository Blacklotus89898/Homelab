# Paste: quick sharing between devices

Status: approved 2026-12-15. Cleanup and the open path revised while planning.

## Intent

Move debug commands, code snippets and the odd file between laptop, phone,
desktop and servers. Put it in on one device, pick it up on another.

## Goals

- Paste text or attach files at `https://paste.lab.home`, open them anywhere.
- Read a paste from a terminal with `curl`.
- Old pastes delete themselves.

**Non-goals:** folder sync and large files (Nextcloud), public sharing, backups.

**Failure even if it works:** it fills the worker disk, or leaks secrets from
debug output to others on the network.

## Approaches

| Option | Trade-off |
|---|---|
| **A. MicroBin (chosen by the user)** | Text and files, kept until the other device is open. Upload, then download. |
| B. PairDrop | Direct device to device, stores nothing. Both devices must be open at once. |
| C. rustypaste | Best from a terminal, poor on a phone. |

Nextcloud is slow for a snippet. Building our own repeats what A does.

## Design

- **App:** `danielszabo99/microbin:2.1.4`, pinned by digest, namespace `paste`,
  golden-path layout (`apps/paste`, `services/paste`, catalog entry, TechDocs).
  One replica, Recreate, non-root, read-only root filesystem.
- **Storage:** 5Gi `local-path` PVC. local-path does not enforce the size, so
  expiry and the file limit are the real controls.
- **Limits:** expiry 24 hours by default, 1 week maximum, no permanent pastes.
  256 MB per file; 32 MB for password-protected files, which MicroBin decrypts
  in memory.
- **Cleanup:** MicroBin only deletes expired pastes when certain pages are
  requested, and that same pass deletes the folder of any upload still in
  progress. So a nightly CronJob requests `/list`; a frequent probe must not.
  Expired pastes are unreadable at once, and their files go within a day.
- **Login:** authentik at the gateway on every path, `/raw/*` included. Only the
  authentik callback and `/static/logo.png` (gateway uptime probe) are outside it.
  Reason: v2.1.4 paste IDs are 16-bit (65,536 values) and its hash IDs are
  unsalted, so any open path could be scanned in minutes.
- **Terminal:** header authentication on the `paste` authentik provider, with an
  app password in `~/.netrc`: `curl -n https://paste.lab.home/raw/<id>`.
  The gateway already forwards the header (ADR 0011 amendment 2026-11-25).
- **Network:** ingress only from the gateway, blackbox-exporter and the cleanup job, because
  MicroBin has no login of its own here. Egress denied. Telemetry (on by
  default) and update checks off.
- **Admin page:** the default password is public, so set one by SealedSecret.
- **Dashboard:** link and status check in Glance.

## User steps

1. Create the `paste` proxy provider and application in authentik, with header
   authentication on, and add it to the embedded outpost.
2. Create an app password for terminal use.

## Done when

- Text and a file go laptop to phone and back, over LAN and WireGuard.
- `curl -n` returns a paste; `/`, `/list`, `/raw/*`, `/upload/*` and `/file/*`
  without login do not.
- A 1-minute paste with a file is gone from disk after the cleanup job runs.
- A 250 MB file uploads; a 300 MB file is refused.

## Left to the builder

CPU and memory sizes, alert thresholds, page title and styling.
