# authentik

Identity provider and SSO. Workloads live in the `default` namespace (historical).

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | server/worker `2025.2.4` digest-pinned; postgres 16.x and redis 7 digest-pinned (`services/authentik/`) |
| SLO | yes | WAL recovered, all 4 deployments serving. `/-/health/ready/` probed service-direct (`authentik.default.svc:9000`) and via `https://auth.lab.home/` (2026-11-05) |
| Recovery | git | Manifests in `services/authentik/`, Application `authentik`; PVC contents = accepted loss (2026-09-29 decision) |

## Overview

| Field | Value |
|---|---|
| Namespace | `default` |
| Image | `ghcr.io/goauthentik/server@sha256:36233579...` (2025.2.4) |
| URL | https://auth.lab.home (NodePort 30080) |

## Login alerts

`login-alerts.yaml` is a blueprint that the worker applies by itself. It pushes to the ntfy topic
`security`: 3 wrong passwords within an hour (then every 20th), a login with a new browser, and a new
user, token or password. Look at the events under Admin interface → Events → Logs. Every login shows
the gateway's address, so authentik can't tell where somebody is.

`app-logins.yaml` is the second blueprint: gateway logins (proxy provider, application, binding,
and the embedded outpost's provider list). The outpost's list there is the whole list, so a provider
added only in the UI is removed the next time the file is applied (when it changes, or the worker
restarts): add new services to the file instead.
So far it holds Glance, Bashboard and Karaoke; the older logins (grove, koillection, paste, romm, warden-console) were made
in the UI and are only listed in the outpost.

## Signing keys (Grove, Warden)

Grove and the Warden console check authentik's login token themselves, against an RS256 key
(`grove-signing`, `warden-console-signing`). authentik 2025.2 removes that key from every proxy
provider when the worker starts, and on every save in the UI, the API or a blueprint. Without it,
every login to those two apps is refused.

`signing-keys.yaml` is a CronJob that runs every 10 minutes. It puts a missing key back and pushes
"Login key restored: <name>" to the ntfy topic `homelab-alerts`; otherwise it changes nothing. After
a worker restart, Grove and Warden can refuse logins for up to 10 minutes plus one. Its log:
`kubectl -n default logs job/<latest authentik-signing-keys job>`. Only add a provider whose app
verifies the token itself.

## Operations

```bash
kubectl -n default rollout restart deployment/authentik-server deployment/authentik-worker
kubectl -n default logs deployment/authentik-server --tail=100
```
