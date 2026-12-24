# audiobookshelf

Self-hosted audiobook and podcast server.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | Digest-only pin (running image predates all current version tags); Renovate will PR the versioned upgrade (`services/audiobookshelf/deployment.yaml`) |
| SLO | no | Media server, no probe |
| Recovery | git | Manifests in `services/audiobookshelf/`, Application `audiobookshelf`; media PVC = accepted loss |

## Overview

| Field | Value |
|---|---|
| Namespace | `audiobookshelf` |
| Image | `ghcr.io/advplyr/audiobookshelf@sha256:180acad3...` (digest-only) |
| URL | https://audiobookshelf.lab.home (NodePort 30030) |

## Operations

The Deployment was paused live from 2026-07 to 2026-12 (ArgoCD showed `Suspended`).
Git now sets `paused: false`, so a live `kubectl rollout pause` is drift that ArgoCD
reverts. The pod is pinned to `k3s-worker-01`, where its `config` and `metadata`
hostPaths live (`/opt/audiobookshelf/`). Those two folders are not backed up (about
1 MB: library database and covers); the media on the share can be rescanned.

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
