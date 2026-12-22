# Glance in k3s (2026-12-22)

**Why:** the start page ran in Docker on LXC 116, updated by `hosts/glance/deploy.sh` over
password SSH. The live file could differ from main (the Brain page was lost that way,
2026-12-16), the tokens sat in a file there, and there was no login. The owner asked to move it.

**Approaches**

| | Picked |
|---|---|
| k3s Deployment, config as kustomize ConfigMaps, ArgoCD | **yes**: like every other service; a merge deploys |
| keep the LXC, deploy it from CI | no: CI would need SSH to the LXC, and there is still no login |
| keep it as it is | no: the drift and the manual deploy stay |

**Decisions**

- `config/glance.yml` and `assets/grove.css` move to `services/glance/`, the only copy. ArgoCD
  doesn't allow kustomize to read outside the app folder, so they can't stay in `hosts/`.
  `deploy.sh` reads them from there until the LXC is switched off.
- Hash-named ConfigMaps (`configMapGenerator`): a change rolls the pod.
- Tokens: SealedSecret `glance-tokens`. Lab CA: cert-manager Certificate (as budget), added with `SSL_CERT_DIR`.
- Login: authentik at the gateway (`glance-login`); `/api/healthz` stays open for the probes. The
  provider, application and outpost entry are a blueprint (`services/authentik/app-logins.yaml`),
  so nothing is clicked in the UI; the outpost list there is complete and owned by git.
- Polling: Reddit feeds every 6 h and GitHub repository widgets every 4 h, because both copies
  share one public address while the LXC still runs.
- Not in the ambient mesh: Glance's tiles are probes (as uptime-kuma).
- Egress: the gateway, the home-network tiles one address and port each (not the firewall,
  router or work laptop), the internet on 80/443. Chat's ingress admits the Glance pod, on its
  own port, so the Chat tile is real.
- Runs as uid 65532 with a read-only root (tested with the v0.8.8 image).

**Left open:** when the LXC is switched off (the owner's call). Tasks and Wishlist stay per
browser; a synced wishlist is a separate request.
