# grove

Daily habit tracker (Grove): today's checklist, streaks and history, installable as an iPhone PWA

| Field | Value |
|---|---|
| Namespace | `grove` |
| Image | `ghcr.io/blacklotus89898/grove:51af21f9e75b64bd6f5f3be25e691c66df36a56a` |
| URL | https://grove.lab.blacklotus89898.ca (trusted certificate). The old `grove.lab.home` redirects there and still serves `/health` and `/api/glance/*` for in-cluster callers |
| Health | `/health` |
| Storage | 1Gi at `/data` (rollout: Recreate) |
| Source | [Blacklotus89898/Grove](https://github.com/Blacklotus89898/Grove) |

## Routes and who can reach them

| Path | Through the gateway | Notes |
|---|---|---|
| `/health` | open on the LAN | `{"ok":true}`; probes and both SLO probes |
| `/metrics` | open on the LAN | Prometheus text, counts only; vmagent scrapes in-cluster |
| `/api/glance/today`, `/api/glance/week` | open on the LAN | Grove demands `Authorization: Bearer` (grove-glance-token); 401 without |
| `/outpost.goauthentik.io/*` | routed to authentik | login callback (`grove-authentik-outpost`, `platform/gateways/routes.yaml`) |
| everything else (SPA, `/api/*`) | authentik login | `grove-login` in `platform/gateways/authz.yaml` |

**Never set `-dev`.** It skips Grove's own auth check. Grove refuses to start
with `-dev` while `GROVE_AUTH_JWKS_URL` or `GROVE_AUTH_AUDIENCE` is set. The
deployment passes no args on purpose: the image CMD (`-db /data/grove.db`)
plus the flag default `-addr :8080` are the production settings.

### Two layers: gateway login and Grove's own JWT check

Grove verifies authentik's signed `X-Authentik-Jwt` on every `/api/*` request
(RS256 key `grove-signing` on the `grove` provider, JWKS
`http://authentik.default.svc:9000/application/o/grove/jwks/`, audience = the
provider's client ID). No valid token → 401, including when authentik is down
or the env vars are missing (fails closed). `X-Authentik-Username` is never
read. The gateway layer below is defence in depth:

1. **The gateway overwrites it.** `grove-login` (`action: CUSTOM`, provider
   `authentik`) covers every path on `grove.lab.home` except `/health`,
   `/metrics` and the outpost callback, so every `/api/*` request goes
   through ext_authz first. The provider (`apps/istio/values.yaml`) has
   `headersToUpstreamOnAllow: [set-cookie, x-authentik-*]`. Istio maps that
   to Envoy's ext_authz `allowed_upstream_headers`: on an allowed request,
   authentik's `X-Authentik-*` headers are added to the request and
   **overwrite** a client-sent header of the same name. A request authentik
   does not allow never reaches Grove (login redirect). Sources: Istio
   MeshConfig `headersToUpstreamOnAllow` ("added or overridden in the
   original request",
   <https://istio.io/latest/docs/reference/config/istio.mesh.v1alpha1/>);
   Envoy ext_authz `allowed_upstream_headers` ("Existing headers will be
   overridden", unlike `allowed_upstream_headers_to_append`,
   <https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/filters/http/ext_authz/v3/ext_authz.proto>).
2. **Nothing else can reach the pod.** `services/grove/networkpolicy.yaml`
   admits on 8080 only the ingress gateway (`istio-system`,
   `istio: gateway`), blackbox-exporter (`monitoring`,
   `app: blackbox-exporter`) and vmagent (`monitoring`,
   `app.kubernetes.io/name: vmagent`, `app.kubernetes.io/instance: vmstack`).
   Any other pod calling `grove-svc` directly, where it could set any header,
   is dropped. That includes uptime-kuma and Grafana: both sit in
   `monitoring`, but they are user-configurable HTTP clients reachable from
   the LAN. **uptime-kuma must monitor Grove at
   `https://grove.lab.home/health`** (the gateway path, `tools/uptime-kuma/monitors.yaml`
   "Front door" group), never `grove-svc` directly.

Do not strip the header with an HTTPRoute `RequestHeaderModifier`: route
filters run after ext_authz has set it, so that would remove authentik's own
value and break every `/api` call.

Remaining direct callers: vmagent and blackbox-exporter. Their requests
(and so their headers) come from config in git: VM CRs and the blackbox
modules. Any pod can ask blackbox-exporter to probe a target, but its modules
send no `X-Authentik-*` header, so that relay can't forge a user.

### Resolved risk: header presence only (fixed 2026-12-13)

Grove phase 1 trusted any non-empty `X-Authentik-Username`. On the first
deploy the route synced ~2 min before `grove-login` and a forged header got
200. Grove now verifies the JWT itself, so a missing `grove-login` yields 401,
not data. Still re-run the forged-header check after changing
`platform/gateways/authz.yaml`.

### Glance token (`/api/glance/*`)

`/api/glance/today` and `/api/glance/week` take `Authorization: Bearer <token>`
instead of the JWT (Glance can't do the authentik login). The token is the
SealedSecret `grove-glance-token` (key `token`, `sealed-glance-token.yaml`);
the Glance LXC holds the same value as `GROVE_GLANCE_TOKEN`. Unset → 503;
wrong → 401; the token opens nothing else. To rotate:

```bash
T=$(openssl rand -hex 32); printf %s "$T" > ~/.grove-glance-token
kubectl create secret generic grove-glance-token -n grove --from-literal=token="$T" \
  --dry-run=client -o yaml \
| kubeseal --controller-name sealed-secrets-controller \
    --controller-namespace sealed-secrets --format yaml \
> services/grove/sealed-glance-token.yaml; unset T
```

then update the Glance LXC env and restart both.

## Evening reminder (ntfy)

Grove can push one reminder a day to the ntfy topic `grove` when habits are
still open. It is off until turned on in Settings, where the time is set too.
`GROVE_NTFY_URL` (server and topic) and `GROVE_PUBLIC_URL` (opened by a tap)
are in `deployment.yaml`; without the first, Settings shows "not set up".
Reading the topic needs the ntfy login (user `phone`, since 2026-12-17).
On iPhone, subscribe on the server's `base-url` (`infrastructure/ntfy/configmap.yaml`).

## Sunday recap (ntfy)

A second push, Sundays at 20:00, with how much of the week was done. It has its
own switch in Settings, off at first, and uses the same topic. It sends counts
only, no habit names. A tap opens `/recap`.

## Finance tab (Tulip)

Trends → Finance shows Tulip's two paper portfolios, read only. `GROVE_TULIP_URL`
is Tulip's address; Grove's code asks only for `/charts.json` and
`/us/charts.json`, with no token, so it cannot approve or stop anything.

Grove asks when someone opens the tab, at most every 10 minutes, and lets every
request finish: Tulip runs its daily backtests inside the first one. If Tulip is
down, the tab shows the last copy and says so. Check:
`kubectl -n grove logs deploy/grove | grep -i tulip` (only failures are logged).

## Saved copies

Grove keeps the latest 5 copies of its database in `/data/backups`, made before
every import, restore and schema upgrade. If that copy fails, an upgrade stops
and Grove does not start. Copies share the volume with the database: only an
export (Settings → Your data) kept elsewhere survives a lost disk.

## Nightly backup

Every night at 08:37 UTC, `backup.yaml` makes a copy and stores it encrypted with
[restic](https://restic.readthedocs.io) in `grove-backup` on the media share. It keeps 14 daily,
8 weekly and 12 monthly copies. The first step runs Grove's own image with
`-snapshot`: it opens the live database read-only (no migration), copies it with
`VACUUM INTO` and checks the copy. `GroveBackupOld` alerts after 2 days without a good copy.

It is a different disk but **the same Proxmox host**: a lost host takes both. For a copy
somewhere else, use Settings → **Your data → Export** now and then.

Once, before the first run: create the folder `grove-backup` on the media share, and save the
content of `~/.grove-backup-password` in the password manager (without it the copies can't be
opened). Then delete that file from the PC.

When you bump the image in `deployment.yaml`, bump it in `backup.yaml` too, in the same PR.

```bash
kubectl -n grove create job --from=cronjob/grove-backup backup-now   # a copy right now
kubectl -n grove logs job/backup-now --all-containers
```

**Restore** to a folder on a PC (Docker, the share, and the password from the password manager):

```bash
docker run --rm -it -v <share>/grove-backup:/backup -v "$PWD/restore:/out" \
  restic/restic:0.20.0 -r /backup restore latest --target /out
```

The result is `grove.db`. The easy way back: Settings → **Your data → Import** checks the file,
shows the counts and saves a copy of the current data first. If Grove can't start, stop it through
git (`replicas: 0`), put the file into the volume as `/data/grove.db` (user 65532), remove any
`grove.db-wal` and `grove.db-shm` beside it, and start it again.

## Before merge (operator, once)

Do both before merging the onboarding PR. Otherwise the pod sits in
`ImagePullBackOff` (private package), or `grove-login` sends every request
to authentik for a host with no provider, so the app can't be reached.

1. Make the GHCR package public ([Image visibility](#image-visibility-once)).
2. Create Grove's authentik provider ([Authentik setup](#authentik-setup-once)).

## Authentik setup (once)

Grove needs its **own** proxy provider. Warden's `warden-console` provider is
*Forward auth (single application)* with one external host
(`https://warden.lab.home`) and has header authentication on, which Warden's
docs say to leave off everywhere else, so `grove.lab.home` can't be added to it.

1. Applications → Providers → Create → **Proxy Provider**: name and slug
   `grove`, **Forward auth (single application)**, external host
   `https://grove.lab.blacklotus89898.ca` (was `grove.lab.home` until 2026-12-23). **Token validity (session duration): 30 days**
   (`days=30`), so the phone stays signed in. Leave **Intercept header
   authentication** off. Leave **Unauthenticated Paths** empty: on a
   matching path authentik allows the request without setting
   `X-Authentik-Username`, so a client-sent one would reach `/api`. `/health`
   and `/metrics` are excluded at the gateway instead.
2. Applications → Create: `grove` (slug too), provider `grove`. Bindings:
   your user only.
3. Outposts → **authentik Embedded Outpost** → edit → add `grove` to the
   selected applications. (`authentik_host` is already
   `https://auth.lab.home` from Warden's setup.)
4. System → Certificates → Generate `grove-signing` (RSA), then set it as the
   `grove` provider's **Signing Key**. Without it authentik signs HS256 and
   Grove rejects every sign-in. Check: `curl -sk
   https://auth.lab.home/application/o/grove/jwks/` lists one RS256 key.

**Checks:** `curl -sk https://grove.lab.home/health` returns `{"ok":true}`;
`https://grove.lab.blacklotus89898.ca` in a browser redirects to `auth.lab.home` and lands
on Today after sign-in; without a session,
`curl -sk -o /dev/null -w '%{http_code}' https://grove.lab.home/api/today` is
a redirect (302), never 200, and stays a redirect with a forged
`-H 'X-Authentik-Username: x'`.

**Direct-pod check** (after merge; expect a timeout, never a response):

```bash
kubectl run -n default np-test --rm -it --image=curlimages/curl --restart=Never -- \
  curl -m5 -H 'X-Authentik-Username: x' http://grove-svc.grove:8080/api/today
```

Also confirm the pod is Ready (kubelet probes pass the policy) and that
vmagent's `grove` target and the `grove-front-door` probe are up.

## Image visibility (once)

GHCR creates a new package **private**, and the pod then sits in
`ImagePullBackOff`. GitHub → Packages → `grove` → Package settings → Change
visibility → Public. Check (200 = public):

```bash
T=$(curl -s "https://ghcr.io/token?scope=repository:blacklotus89898/grove:pull" | jq -r .token)
curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $T" \
  -H 'Accept: application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json' \
  https://ghcr.io/v2/blacklotus89898/grove/manifests/ed17d89cc26ce2ea059499a61d45de2098faad22
```

## iPhone

Install the lab CA and add Grove to the home screen:
[iOS: trust the homelab CA](https://github.com/Blacklotus89898/Homelab/blob/main/docs/runbooks/ios-homelab-ca.md)
(`docs/runbooks/ios-homelab-ca.md`).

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
