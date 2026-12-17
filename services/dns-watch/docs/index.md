# dns-watch

Pushes to the ntfy topic `security` when a device looks up a site that is known for malware,
phishing or remote control of infected devices. Pi-hole blocks the lookup; this says **which
device asked**. Ads and trackers are ignored.

It also pushes **New device seen by Pi-hole** when a device uses Pi-hole for the first time. That is a
second pair of eyes for lan-watch, so a new device often gives two pushes. A device whose address
starts with `ip-` has no known MAC address. Restarting within 10 minutes of a push can repeat it.

## Set up in Pi-hole (http://192.168.0.53/admin)

1. **Lists:** add this address as a blocklist, with the comment `security`. The comment is the mark
   that dns-watch looks for.
   `https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/adblock/tif.medium.txt`
2. **Tools → Update Gravity.** About 280,000 sites, 36 MB on disk.
3. **Settings → Web interface / API** (switch to *Expert*): configure an app password. It is sealed
   as `dns-watch-pihole`, key `app-password`. It can't change settings, but it can turn blocking
   off and edit lists, so treat it like the admin password.

## When it alerts

- **Once, while somebody was browsing:** usually a bad link, an ad or a phishing mail. It was
  blocked. Nothing to do, but don't type passwords on that site.
- **Again and again, or while nobody uses the device:** treat the device as infected. Follow the
  runbook `device-compromised` in DaVinci.
- **A site you trust:** allow it in Pi-hole (Domains → add to allowlist).
- `192.168.0.108` means an app in the cluster asked.

The same device and site are reported once a day.

## Exempt addresses

`EXEMPT_IPS` in `deployment.yaml` (now `192.168.0.103`, a work laptop) is never reported. Pi-hole still
blocks dangerous sites for it, if it uses Pi-hole.

## What it can't see

- Devices that don't use Pi-hole: own DNS settings, DNS over HTTPS in a browser, iCloud Private
  Relay, a VPN, or mobile data.
- Malware that connects to an address without a lookup, or to a site that no list knows yet.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | tag and digest |
| SLO | no | no page to probe; not ready when Pi-hole doesn't answer or no list is marked |
| Recovery | git | no state |
