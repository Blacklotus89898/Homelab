# glance

The start page: <https://glance.lab.home>, on the home network or over WireGuard. It is
[Glance](https://github.com/glanceapp/glance) with the pages Home, Grove, Montréal, Career, Brain,
Homelab, Finance and Tech.

## Change the page

Edit `config/glance.yml` (or `assets/grove.css`) and merge. Kustomize turns both into ConfigMaps
whose names carry a hash, so ArgoCD rolls the pod; nothing to run by hand.

- Glance expands `${VAR}` everywhere in the file, comments included, and won't start if one is unset.
  Only `GROVE_GLANCE_TOKEN` and `NTFY_GLANCE_TOKEN` are set.
- Check a change locally: `docker run --rm -e GROVE_GLANCE_TOKEN=x -e NTFY_GLANCE_TOKEN=x -v "$PWD/config:/app/config:ro" glanceapp/glance:v0.8.8 config:validate`
  (it always exits 0, so read the output).
- A **status tile on a new home-network address** also needs its address and port in
  `networkpolicy.yaml`, or it shows "down". `*.lab.home` and the internet need nothing.

## Login

| Path | Who gets in |
|---|---|
| `/api/healthz` | anyone on the LAN or WireGuard (uptime probes) |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |
| everything else | authentik login (`glance-login`, `platform/gateways/authz.yaml`) |

## Setup (once)

In authentik (<https://auth.lab.home>), as for Koillection:

1. **Provider:** Proxy provider, *Forward auth (single application)*, external host
   `https://glance.lab.home`.
2. **Application:** name and slug `glance`, with that provider; bind it to your own user.
3. **Outpost:** add the application to the embedded outpost.

Until then the page answers with an error; the old copy keeps working.

## Data

None in the cluster. The **Tasks** and **Wishlist** boxes are kept by each browser, per address:
on `glance.lab.home` they start empty, so copy the items over from `http://glance.home:8080`
by hand. Clearing the browser's site data deletes them.

## Tokens

`sealed-tokens.yaml` holds `GROVE_GLANCE_TOKEN` (the same value as `grove-glance-token` in
`services/grove`) and `NTFY_GLANCE_TOKEN` (may read only the topics security and homelab-alerts,
`infrastructure/ntfy`). The owner keeps copies in `~/.grove-glance-token` and
`~/.ntfy-glance-token`. To rotate: change the token at its source, update the file, then reseal:

```sh
d=$(mktemp -d); tr -d '\r\n' < ~/.grove-glance-token > $d/GROVE_GLANCE_TOKEN
tr -d '\r\n' < ~/.ntfy-glance-token > $d/NTFY_GLANCE_TOKEN
kubectl create secret generic glance-tokens -n glance --dry-run=client -o yaml \
  --from-file=$d/GROVE_GLANCE_TOKEN --from-file=$d/NTFY_GLANCE_TOKEN \
  | kubeseal --controller-namespace sealed-secrets --controller-name sealed-secrets-controller --format yaml \
  > services/glance/sealed-tokens.yaml; rm -rf $d
```

Then keep the comment at the top of the file and restart the pod (`envFrom` is read at start):
`kubectl -n glance rollout restart deploy/glance`.

## The old copy

The LXC at `http://glance.home:8080` (`hosts/glance/deploy.sh`) reads the same `config/glance.yml`
and `assets/`, so both show the same page. Once the new address has been used for a while:
stop the container on CT 116, remove its Uptime Kuma monitor, then `hosts/glance/`.
