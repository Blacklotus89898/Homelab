# audiobookshelf

Self-hosted audiobook and podcast server.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | Digest-only pin (running image predates all current version tags); Renovate will PR the versioned upgrade (`services/audiobookshelf/deployment.yaml`) |
| SLO | no | Application Suspended by design - media server, no probe |
| Recovery | git | Manifests in `services/audiobookshelf/`, Application `audiobookshelf`; media PVC = accepted loss |

## Overview

| Field | Value |
|---|---|
| Namespace | `audiobookshelf` |
| Image | `ghcr.io/advplyr/audiobookshelf@sha256:180acad3...` (digest-only) |
| URL | https://audiobookshelf.lab.home (NodePort 30030) |

## Operations

The live Deployment is **paused** (that is why ArgoCD shows `Suspended`), so a restart
or a new image does nothing until `kubectl rollout resume`. The running pod still has
the older `:latest` spec, not the digest in git.

### Restart

```bash
kubectl rollout restart deployment/audiobookshelf -n audiobookshelf
```

### Logs

```bash
kubectl logs -n audiobookshelf deployment/audiobookshelf -f
```

### Scale down / up

Change `replicas` in `services/audiobookshelf/deployment.yaml` in a PR. ArgoCD reverts a live
`kubectl scale`.

## ArgoCD

Managed by ArgoCD Application `audiobookshelf`. To force a sync:

```bash
argocd app sync audiobookshelf
```
