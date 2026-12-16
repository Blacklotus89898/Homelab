# mtl

Montréal metro status, live STM buses, city events, BIXI stations and a bus + metro map.
It feeds the Glance Montréal page (ADR 0013), and tech events and open jobs for the Career page.

| Field | Value |
|---|---|
| Namespace | `mtl` |
| Image | `ghcr.io/blacklotus89898/mtl:<sha>` (see `deployment.yaml`) |
| URL | https://mtl.lab.home (map at `/map`) |
| Health | `/health` |
| Storage | none; `/tmp` emptyDir 200Mi for the daily GTFS zip |
| Source | [Blacklotus89898/MTL-Events](https://github.com/Blacklotus89898/MTL-Events) |

## Routes

All open on the LAN through the gateway, no login (public transit data).

| Path | What | Refresh |
|---|---|---|
| `/api/metro` | 4 metro lines, `normal` / `disrupted` / `unknown` + message (STM i3) | 120 s |
| `/api/buses?routes=24,80` | every live STM bus (GTFS-RT); `routes` filters, max 50 | 30 s |
| `/api/events?days=14` | city events, Données Québec, `days` 1–31 | 1 h |
| `/api/shapes` | metro + bus route lines, GeoJSON, ETag | 24 h |
| `/api/bixi` | BIXI stations: bikes, e-bikes, docks (GBFS) | 60 s |
| `/map?routes=24,80&bixi=1` | MapLibre map, route picker, legend; OpenFreeMap tiles | — |
| `/events` | city events calendar page | — |
| `/api/tech` | tech and startup events, next 12 months (Luma, Meetup, dev.events, confs.tech) | 6 h |
| `/api/jobs?all=1` | open tech jobs (Simplify list, Greenhouse and Ashby boards); without `all=1`, the default role and level filter | 6 h |
| `/tech`, `/jobs` | list + calendar pages, embedded in the Glance Career page; `?region=montreal&view=calendar` | — |
| `/health`, `/metrics` | probes; Prometheus | — |

Unavailable feeds return `{"available": false}`. A failed poll retries sooner
than its interval (shapes 10 min, events 5 min, tech and jobs 15 min). Tech and jobs have many
upstreams: one that fails keeps its last good items and shows `ok: false` in `sources`.

## The STM key

SealedSecret `mtl-stm` (`sealed-stm.yaml`), env `STM_API_KEY`. It is sent only as
the `apiKey` header (no redirects followed) and never logged. Without it, metro
and buses stay `available: false` and `mtl_feed_failure_total` counts up.

**Rotate:** get a new key at the STM developer portal, then:

```bash
kubectl create secret generic mtl-stm -n mtl --from-literal=STM_API_KEY="$(grep ^STM_API_KEY= ~/dev/MTL-Events/.env | cut -d= -f2-)" \
  --dry-run=client -o yaml | kubeseal --controller-name sealed-secrets-controller \
  --controller-namespace sealed-secrets --format yaml > services/mtl/sealed-stm.yaml
```

PR, merge, then `kubectl -n mtl rollout restart deploy/mtl`.

## Metrics

`mtl_feed_success_total{feed}`, `mtl_feed_failure_total{feed}`,
`mtl_feed_last_success_timestamp_seconds{feed}` (feeds: metro, buses, events,
shapes, bixi, tech, jobs), `mtl_vehicles`, `mtl_http_requests_total{path}`.

## Who can reach the pod

Only the gateway, vmagent and blackbox-exporter (`networkpolicy.yaml`, same
selectors as Grove). uptime-kuma checks `https://mtl.lab.home/health`.
