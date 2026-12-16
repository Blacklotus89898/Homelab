# Chat: private messages and video calls for family and friends

Status: approved 2026-12-16. The user wants chat first and calls as a possible second phase.

- **Phase 1 (now):** Synapse, PostgreSQL, the HTTPS proxy, accounts, notifications.
- **Phase 2 (when the user asks):** LiveKit, lk-jwt-service and the call test. It adds to phase 1
  and replaces nothing. Ports UDP 30021 and TCP 30022 stay closed until then.

## Intent

A private place to write to and call family and friends, on our own hardware.

## Goals

- Text, photos and files, 1-to-1 and in groups, end-to-end encrypted.
- 1-to-1 voice and video calls now. Group calls use the same setup, so they need no rebuild.
- One phone app for everybody: Element X, on iPhone and Android.
- Reachable only from the home network and WireGuard. Nothing new is opened on the router.

**Non-goals:** contact with other Matrix servers, bridges to other chat apps, public sign-up,
use without the VPN, call recording, our own chat app.

**Failure even if it works:** a relative cannot log in without help, calls do not ring, a friend
can reach the other home services, or a message or call leaves the house unencrypted.

## Approaches

| Option | Trade-off |
|---|---|
| **A. Matrix: Synapse, LiveKit, Element X (chosen by the user)** | Same app on every phone, group calls later. The most server parts. |
| B. XMPP (Snikket) | Lightest. Different apps per phone; no proof found that group calls work. |
| C. Own web app | Full control. We would write the encryption, and ringing a locked phone is unreliable. |

**Chat server (builder's call): Synapse 1.167, not Continuwuity.** Continuwuity is smaller, but
its call guide pins the older lk-jwt-service 0.10.1. The current version (0.11) is documented
for Synapse 1.167 or later, and depends on features that Synapse has.

## Design

```
phone (WireGuard) --- TCP 30020 ---> nginx --+--> Synapse --> PostgreSQL
   Element X                                 +--> lk-jwt-service (call tickets)
      |                                      +--> LiveKit (call signalling)
      +------ UDP 30021 (TCP 30022) -------> LiveKit (sound and video)
```

| Part | Job |
|---|---|
| Synapse + PostgreSQL | accounts, rooms, encrypted messages and files |
| LiveKit 1.14 | carries the calls; also 1-to-1 ones, so two phones never need to reach each other |
| lk-jwt-service 0.11 | checks that a caller is in the room, then gives a ticket for LiveKit |
| nginx | HTTPS on the chat port, and nothing else behind it |

- **Address:** `https://chat.<domain>:30020`. A public DNS record points to `192.168.0.108`,
  because friends cannot reach the Pi-hole.
- **Certificate:** Let's Encrypt through a new cert-manager DNS-01 issuer. It needs a domain at a
  provider with a DNS API; the API token is a SealedSecret.
- **Own port, not the gateway:** port 443 on that address also serves every `*.lab.home` app, so
  friends must not get it. Their firewall rule allows `192.168.0.108`, TCP 30020, UDP 30021 and
  TCP 30022. Never 30443: that is ArgoCD.
- **Matrix name:** `chat.<domain>`. It is part of every user name and can never change.
- **LiveKit network:** one UDP port, `use_external_ip: false`, `node_ip: 192.168.0.108`. Node ports
  equal the container ports.
- **No Google STUN:** LiveKit clients use Google's STUN servers by default, which shows Google the
  caller's IP address. We replace that default.
- **Call setup for clients:** Synapse lists LiveKit under `matrix_rtc.transports` in both the new
  and the old form, and serves OpenID checks without the federation API.
- **Closed server:** federation off, sign-up off, URL previews off, usage reports off. The owner
  creates accounts with one documented command and gives each person a long random password.
  Element X probably cannot change it without Matrix Authentication Service; the owner can reset it.
- **Uploads:** 50 MB per file, 10 Gi volume (the worker has 27 GB free).
- **Cluster:** golden path in namespace `chat`, not in the mesh, memory limits about 2.5 GiB in total.
- **Outbound:** only HTTPS to the push gateway, and DNS. Everything else is denied. Inside the
  namespace, only the connections in the drawing plus LiveKit's webhook to lk-jwt-service.
- **Alerts:** chat page down, certificate close to expiry; LiveKit down in phase 2. The existing
  worker disk alert covers the volumes, because local-path volumes have no size of their own.

## What stays visible, even with encryption

- **The server** sees who talks to whom and when, room names, and file sizes. Not the content.
- **Apple, Google and Element** (which runs the push gateway) see that a phone got a notification.
  Not the text or the sender.
- **Everybody** can see that the domain exists.

## Limits to accept

- While a phone's VPN is off, it gets no messages and does not ring.
- **No backup**, as for the rest of the cluster (ADR 0003). If the worker's disk fails, the
  accounts, history and files are lost.
- Each person must save a recovery key. Without it, a new phone cannot read old messages, and
  the owner cannot help.

## Start of phase 2: a throwaway test

Calls on self-hosted servers are the main risk. An open report (element-x-android #8381) describes
our case: calls fail when both phones are on the server's own network. So before LiveKit goes to the cluster:

1. Run the four parts in Docker on the desktop, with a `lab.home` certificate and test accounts.
2. Call between two devices: both on Wi-Fi, one on WireGuard over mobile data, then both on WireGuard.
3. Check that a locked phone rings, and that no traffic goes to Google STUN.

It costs no domain and is deleted afterwards. If calls fail and we cannot fix them, we go back to
the choice of approach.

## User steps

1. Buy a domain and create an API token for its DNS.
2. Add the firewall rule for each friend on the WireGuard container.
3. Create the accounts, and help each person install WireGuard and Element X.

## Done when

- Phase 1: two people on WireGuard, on an iPhone and an Android phone, write and send a photo. A
  locked phone shows a notification.
- Phase 2: they make a 10-minute video call, a locked phone rings, and a call with three people works.
- From a friend's VPN profile, no other port or `*.lab.home` app answers.
- A stranger cannot sign up, and the server talks to no other Matrix server.
- After a restart, all messages and files are still there.

## Builder's calls

- Synapse over Continuwuity, nginx, port numbers, sizes and limits.
- Password login, without Matrix Authentication Service. Logging in by QR code is therefore not available.
- Element Web for computers comes later, if somebody asks.
