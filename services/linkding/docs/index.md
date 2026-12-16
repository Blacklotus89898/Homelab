# linkding

Self-hosted bookmark manager.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | `1.47.0@sha256:e35cb50e...` - promoted after staging rehearsal 2026-10-14; Renovate PRs the bumps |
| SLO | yes | Blackbox probe on :30090 (`infrastructure/blackbox-exporter/vmprobe.yaml`) |
| Recovery | git | Manifests in `services/linkding/`, Application `linkding`; bookmarks PVC = accepted loss |

## Overview

| Field | Value |
|---|---|
| Namespace | `linkding` |
| Image | `sissbruecker/linkding:1.47.0@sha256:e35cb50e...` |
| URL | https://linkding.lab.home (NodePort 30090) |

## Operations

### Restart

```bash
kubectl rollout restart deployment/linkding -n linkding
```

### Logs

```bash
kubectl logs -n linkding deployment/linkding -f
```

### Scale down / up

Change `replicas` in `services/linkding/deployment.yaml` in a PR. ArgoCD reverts a live
`kubectl scale`.

## ArgoCD

Managed by ArgoCD Application `linkding`. To force a sync:

```bash
argocd app sync linkding
```
