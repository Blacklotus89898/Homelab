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

## Routes and who can reach them

| Path | Through the gateway | Notes |
|---|---|---|
| `/health` | open on the LAN | `{"ok":true}`; probes and both SLO probes |
| `/metrics` | open on the LAN | Prometheus text, counts only; vmagent scrapes in-cluster |
| `/outpost.goauthentik.io/*` | routed to authentik | login callback (`grove-authentik-outpost`, `platform/gateways/routes.yaml`) |
| everything else (SPA, `/api/*`) | authentik login | `grove-login` in `platform/gateways/authz.yaml` |

**Never set `-dev`.** It makes Grove skip the `X-Authentik-Username` check, so
anyone who can reach the pod is a signed-in user. The deployment passes no
args on purpose: the image defaults (`-addr :8080 -db /data/grove.db`) are
the production ones.

### Why Grove may trust `X-Authentik-Username`

Grove takes the user from that header on `/api/*` and answers 401 without it.
The header can only come from authentik because:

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
   admits only the ingress gateway (`istio-system`, `istio: gateway`) and
   the `monitoring` namespace (vmagent, blackbox-exporter, uptime-kuma) on
   8080. A pod in another namespace calling `grove-svc` directly, where it
   could set any header, is dropped.

Do not strip the header with an HTTPRoute `RequestHeaderModifier`: route
filters run after ext_authz has set it, so that would remove authentik's own
value and break every `/api` call.

Residual trust: pods in `monitoring` can still call Grove directly with a
forged header. Warden avoids this class entirely by verifying authentik's
signed `X-Authentik-Jwt` (ADR 0011 amendment 2026-11-24 (2)); Grove could do
the same later.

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
   `https://grove.lab.home`. **Token validity (session duration): 30 days**
   (`days=30`), so the phone stays signed in. Leave **Intercept header
   authentication** off.
2. Applications → Create: `grove` (slug too), provider `grove`. Bindings:
   your user only.
3. Outposts → **authentik Embedded Outpost** → edit → add `grove` to the
   selected applications. (`authentik_host` is already
   `https://auth.lab.home` from Warden's setup.)

**Checks:** `curl -sk https://grove.lab.home/health` returns `{"ok":true}`;
`https://grove.lab.home` in a browser redirects to `auth.lab.home` and lands
on Today after sign-in; without a session,
`curl -sk -o /dev/null -w '%{http_code}' https://grove.lab.home/api/today` is
a redirect (302), never 200, and stays a redirect with a forged
`-H 'X-Authentik-Username: x'`.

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
