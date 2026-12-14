# grove

Daily habit tracker (Grove): today's checklist, streaks and history, installable as an iPhone PWA

| Field | Value |
|---|---|
| Namespace | `grove` |
| Image | `ghcr.io/blacklotus89898/grove:ed17d89cc26ce2ea059499a61d45de2098faad22` |
| URL | https://grove.lab.home |
| Health | `/health` |
| Storage | 1Gi at `/data` (rollout: Recreate) |
| Source | [Blacklotus89898/Grove](https://github.com/Blacklotus89898/Grove) |

## Deploy a new version

The service repo's CI pushes `:<commit sha>`. Bump `image:` in
`services/grove/deployment.yaml` in a PR, and ArgoCD rolls it out.

## Operations

```bash
kubectl -n argocd get app grove                 # Synced / Healthy
kubectl -n grove get pods,svc
kubectl -n grove logs deploy/grove -f
```

Restarts and scaling go through git (Homelab CLAUDE.md: no live `kubectl` edits).
