# warden

Read-only SRE investigator (ADR 0011). Alertmanager routes warning/critical alerts to it first (`continue: true`); it collects a read-only evidence bundle (pods, logs, events, ArgoCD, nodes, the alert's metric, KB hits), appends it to its journal and sends a redacted ntfy digest on topic `warden`.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | commit-sha tag `ghcr.io/blacklotus89898/warden:<sha>` |
| SLO | yes | `/health` service-direct + `https://warden.lab.home/map` gateway probes |
| Recovery | git | Manifests in `services/warden/`; journal PVC = accepted loss |

## Overview

| Field | Value |
|---|---|
| Namespace | `warden` |
| URL | https://warden.lab.blacklotus89898.ca/map, trusted certificate (`warden.lab.home` redirects, but still serves `/map`, `/services` and `/health` for the probes) (routed: `/map`, `/services`, `/health`, and `/console` behind authentik; `/investigations` and `/metrics` stay in-cluster) |
| Boundary | SA can get/list pods, logs, events, nodes, applications; no secrets, exec, delete or patch |

## Operations

### Status

```bash
kubectl -n argocd get application warden
kubectl get -n warden deployment/warden
```

### Logs

```bash
kubectl logs -n warden deployment/warden -f
```

### Who can reach Warden

`networkpolicy.yaml` admits only the monitoring namespace (Alertmanager, vmagent,
blackbox-exporter, Uptime Kuma) and the Istio gateway. `POST /alerts` and
`GET /investigations` have no login of their own, so this list is what stops another pod
from injecting a fake alert or reading bundles. A new in-cluster caller must be added
there, or its requests time out. `kubectl port-forward` still works.

### Nightly backup

The journal (`warden-data`, `/data/warden.db`) is copied every night at 08:57 UTC by
`warden-backup` (`backup.yaml`) with [restic](https://restic.readthedocs.io) to
`warden-backup` on the media share. It keeps 14 daily, 8 weekly and 12 monthly copies. The
first step runs Warden's own image with `-snapshot`: it opens the live journal read-only,
copies it with `VACUUM INTO` and checks the copy. `WardenBackupOld` alerts after 2 days
without a good copy.

It is a different disk but **the same Proxmox host**: a lost host takes both.

Once, before the first run: create the folder `warden-backup` on the media share, and save
the content of `~/.warden-backup-password` in the password manager (without it the copies
can't be opened). Then delete that file from the PC.

When you bump the image in `deployment.yaml`, bump it in `backup.yaml` too, in the same PR.

```bash
kubectl -n warden create job --from=cronjob/warden-backup backup-now   # a copy right now
kubectl -n warden logs job/backup-now --all-containers
```

Restore (Warden stopped, so nothing writes meanwhile): `restic restore latest --host warden
--target <dir>` with the password, then put `warden.db` back on `warden-data` and start Warden.

**Restore tested** 2026-12-24 in a throwaway pod (`warden -snapshot` on the copy: integrity ok, 1,709 events). To repeat it without touching live data:
[restore test runbook](https://github.com/Blacklotus89898/Homelab/blob/main/docs/runbooks/restore-test.md).

## Console (operator)

`https://warden.lab.blacklotus89898.ca/console` — sign in with authentik. Investigation
pages, "investigate now", and per namespace: what changed, blast radius,
traffic. Every phone push on `warden` opens its investigation here.

**One-time authentik setup** (done 2026-11-25; the gateway policy is in git).
To redo it (e.g. after losing authentik's database):

1. Providers → Create → **Proxy Provider**: name `warden-console`,
   **Forward auth (single application)**, external host
   `https://warden.lab.blacklotus89898.ca` (was `warden.lab.home` until 2026-12-23), **Intercept header authentication** on (lets a
   terminal client sign in with an app password; ADR 0011 amendment
   2026-11-25). Leave header auth off on every other provider.
2. A **dedicated signing key**: System → Certificates → Generate
   `warden-console-signing`. authentik 2025.2 shows no signing-key field for
   proxy providers (UI or API), and without one the JWKS is empty and Warden
   rejects every token (HS256). Set it from the cluster:
   `kubectl -n default exec deploy/authentik-worker -- ak shell -c "from authentik.providers.proxy.models import ProxyProvider as P; from authentik.crypto.models import CertificateKeyPair as K; p=P.objects.get(name='warden-console'); p.signing_key=K.objects.get(name='warden-console-signing'); p.save()"`
   Check: the JWKS URL below lists one RS256 key.
3. Applications → Create: `warden-console` (slug too), provider
   `warden-console`. Bindings: your user only (`akadmin`).
4. Outposts → **authentik Embedded Outpost** → edit → add `warden-console`,
   and set its config `authentik_host: https://auth.lab.home`. The embedded
   outpost builds the login redirect from `authentik_host`
   (`authentik_host_browser` is ignored for it); left at the NodePort
   (`http://192.168.0.112:30080`) the login page is served over plain HTTP.
5. The provider's **Client ID** goes in `WARDEN_AUTH_AUDIENCE` in
   `services/warden/deployment.yaml` (PR). Without it the console refuses
   every sign-in, so tokens minted for other apps can't pass.

**Checks:** `/console` without a session redirects to `auth.lab.home`; after
sign-in the header shows "signed in as <you>". "not signed in" with the page
loaded means Warden can't verify the token: check the provider's signing key
and that the JWKS answers:
`kubectl -n warden exec deploy/warden -c kb-davinci -- wget -qO- http://authentik.default.svc:9000/application/o/warden-console/jwks/`
