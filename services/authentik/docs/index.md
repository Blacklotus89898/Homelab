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

## Operations

```bash
kubectl -n default rollout restart deployment/authentik-server deployment/authentik-worker
kubectl -n default logs deployment/authentik-server --tail=100
```
