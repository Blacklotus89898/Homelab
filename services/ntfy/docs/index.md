# ntfy

Push notification server. Publishers to topic `homelab-alerts`: vmalertmanager, ArgoCD notifications, Uptime Kuma and the heartbeat CronJob. Warden publishes to `warden`, Grove (evening reminder) to `grove`, Petal to `petal`, Tulip to `tulip-approvals`. `security` is for intrusion alerts.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | `binwiederhier/ntfy:v2.28.0` |
| SLO | yes | `https://ntfy.lab.home/` gateway probe |
| Recovery | git | Manifests in `infrastructure/ntfy/`; no persistent state |

## Overview

| Field | Value |
|---|---|
| Namespace | `monitoring` |
| URL | https://ntfy.lab.home/ (NodePort 30310) |
| In-cluster | http://ntfy.monitoring.svc |

## Access

- **Reading** needs the user `phone`. In the ntfy app: Settings, Manage users, add
  `http://192.168.0.108:30310` with that user and its password.
- **Sending** needs no login, but only to the topics listed in `auth-access`
  (`infrastructure/ntfy/configmap.yaml`). **A new topic must be added there first**,
  or its messages get a 403.
- The login travels over plain HTTP on the home network; away from home, use the VPN.

### Change the password

1. Make a hash: `docker run --rm -it binwiederhier/ntfy:v2.28.0 user hash`
2. Seal `phone:<hash>:user` as key `NTFY_AUTH_USERS` of secret `ntfy-auth` (namespace
   `monitoring`) into `infrastructure/ntfy/sealed-auth.yaml`.
3. Change `homelab.io/config-version` in `deployment.yaml`, so the pod restarts.

## Operations

### Status

```bash
kubectl -n argocd get application ntfy
kubectl get -n monitoring deployment/ntfy
```

### Logs

```bash
kubectl logs -n monitoring deployment/ntfy -f
```
