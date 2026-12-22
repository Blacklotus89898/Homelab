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
added only in the UI is removed at the next hourly run: add new services to the file instead.
So far it holds Glance; the older logins (grove, koillection, paste, romm, warden-console) were made
in the UI and are only listed in the outpost.

## Operations

```bash
kubectl -n default rollout restart deployment/authentik-server deployment/authentik-worker
kubectl -n default logs deployment/authentik-server --tail=100
```
