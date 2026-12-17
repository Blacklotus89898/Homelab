# lan-watch

Pushes to the ntfy topic `security` when a device that was never seen before appears on
`192.168.0.0/24`. About 250 lines of Python (`lan_watch.py`), no web page, no open port.

It listens to ARP all the time and asks every address once per 5 minutes, so it also finds
devices that stay quiet. A device is known by its MAC address.

| Push | Meaning |
|---|---|
| **LAN watch started** | First run: the list of everything it found. Check that you know them all |
| **New device on your network** | A MAC address it has never seen |
| **Router address answered by another device** | Another device says it is `192.168.0.1`. Either you changed the router, or somebody is redirecting your traffic |

## When a new device appears

1. **Is it yours?** A new phone, a new Proxmox guest (the push says so), or a phone that
   changed its "private Wi-Fi address" all look new.
2. **Not yours:** block it in the router, change the Wi-Fi password, then look at what it did
   (decoy alerts, Pi-hole).

A device is reported once and then counts as known. To see the list:
`kubectl -n lan-watch exec deploy/lan-watch -- cat /data/known.json`

## Exempt addresses

`EXEMPT_IPS` in `deployment.yaml` (now `192.168.0.103`, a work laptop) is never asked by the scan. If
another device takes that address, it is still reported once it makes itself heard on the network. Reserve the
address for the laptop in the router, because the exemption follows the address.

## What it can't see

- Now and then a device for a while: on 2026-12-17 it found a Wi-Fi laptop 30 minutes late, although
  the laptop was online. Cause unknown; scan speed was ruled out. dns-watch also reports new
  devices, as soon as they use Pi-hole.
- A device that copies the MAC address of one it already knows.
- Other networks: the VPN, the isolated lab, a guest Wi-Fi.
- What devices do. It only sees that they are there.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | tag and digest |
| SLO | no | no page to probe; the pod restarts when it hears nothing for 15 minutes |
| Recovery | git | without its list it starts over with one push |
