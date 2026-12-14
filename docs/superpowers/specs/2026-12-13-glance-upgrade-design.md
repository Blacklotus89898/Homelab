# Glance upgrade: Montréal, Grove and a daily joke — design

Date: 2026-12-13 · Status: draft for approval

## Intent

Glance is the homelab's start page. It should also be the place to see the day in
Montréal and in Grove: is the metro running, where is my bus, what is on in town,
how are my habits going, plus one joke. Everything stays on the home network.
The STM key the user already has is used from the homelab, never exposed.

Success: opening Glance answers "can I take the metro / when is the bus / what is
on / did I do my habits" without opening another app.

## Goals

- A new **`mtl` service** on k3s: metro status, live bus positions, Montréal
  events, and a bus + metro map page. Uses the user's STM key server-side.
- A new **Montréal** Glance page and a new **Grove** Glance page; small widgets on
  **Home**.
- Martlet's public **Explore map** embedded for places (no Martlet code changes).
- **Grove** gets Glance endpoints (its phase 5) and, first, the login-token fix.
- A **joke of the day**.

## Non-goals

- Changing Martlet. The service does not call Martlet; Glance only embeds its
  public Explore page.
- Google Maps (user decided against: billing and key handling).
- Signing in to Martlet inside Glance (third-party cookies make it unreliable).
- Public internet exposure. Trip planning. Ticketmaster/Eventbrite (broken in
  MTL-Events; later).

## Anti-goals

- The STM key reaching a browser, a log line, or git in plain text.
- Glance becoming slow or broken when STM or Données Québec is down: every
  widget must degrade to a short "unavailable" line.
- Grove data readable without auth, as happened for ~2 min on the phase 1 deploy.

## Approaches (decided)

- A: embed Martlet pages only. Rejected: looks bolted on, logged out in frames.
- B: Martlet serves JSON to Glance. Chosen first, then **dropped by the user**:
  wants to be decoupled from Martlet and use the key they already hold.
- **C: own homelab service** (chosen). Duplicates some logic Martlet has, but owns
  its data, key and uptime.
- Map: Google Maps base (chosen, then dropped by the user). **Final:** places
  come from the embedded Martlet Explore map; bus and metro get their own
  OpenStreetMap-based map in `mtl`.

## Parts and order

Three repos, one plan and one PR each, shipped in this order:

1. **Grove** (repo `Blacklotus89898/Grove`): security fix, then Glance endpoints.
2. **`mtl` service** (repo grown from `~/dev/MTL-Events`, `Blacklotus89898/MTL-Events`).
3. **Glance + onboarding** (repo Homelab): `hosts/glance/glance.yml`,
   `services/mtl`, secrets.

### 1. Grove

- **JWT check (fail closed).** `/api/*` requires `X-Authentik-Jwt` verified
  against the `grove` provider's JWKS, audience = the provider's client ID, as
  Warden does (ADR 0011 amendment 2026-11-24 (2); `services/warden`). The
  username comes from the verified token, not from `X-Authentik-Username`. No
  valid token → 401. `-dev` keeps its bypass for local work only.
- **Glance endpoints** (from the Grove spec):
  - `GET /api/glance/today`: today's habits (name, category color, done), done
    count / total, best current streak.
  - `GET /api/glance/week`: per-category consistency for the last 7 days.
  - Both include `tree_svg` (inline SVG markup, current theme Night to match
    dark Glance).
- **Glance auth:** these two paths are excluded from `grove-login` by path and
  require `Authorization: Bearer <token>`. The token is a sealed secret in the
  cluster and in the Glance LXC's environment. Constant-time compare; missing
  token config → endpoints return 503 (fail closed).

### 2. `mtl` service

Python (the existing MTL-Events code is Python and already parses STM's
GTFS-RT). Small HTTP app, one container, no database (in-memory cache).

| Endpoint | Source | Refresh | Shape |
|---|---|---|---|
| `GET /api/metro` | STM i3 `/pub/od/i3/v2/messages/etatservice` (key) | 2 min | 4 lines: id, name, color, `ok`/`disrupted`, message (plain text) |
| `GET /api/buses` (optional `?routes=24,80`) | STM GTFS-RT `/pub/od/gtfs-rt/ic/v2/vehiclePositions` (key) | 30 s | vehicles: route, lat, lon, bearing, updated |
| `GET /api/events?days=14` | Données Québec `vmtl-evenements` (CKAN `datastore_search_sql`; same dataset Martlet ADR 0077 reads) | 1 h | title, start, end, place, lat/lon, url; sorted by start; downtown first |
| `GET /map` | page | — | OSM tiles + MapLibre; metro lines coloured by status; live bus dots; route filter |
| `GET /health`, `/metrics` | — | — | as other services |

- Metro rules as Martlet ADR 0074 (a line alert names route 1/2/4/5, has no
  stop code, is active now; newest wins). STM message HTML is stripped to text.
- Metro line and route geometry come from STM's static GTFS, downloaded at
  start-up and daily; no key needed.
- Upstream failure: serve the last good value with its age; before the first
  success, return `{"available": false}`. 5 s upstream timeout.
- **Auth:** none on the JSON and map (non-personal public transit data), LAN
  only via the gateway; no route outside. The STM key is a sealed secret
  `mtl-stm` → env `STM_API_KEY`; never logged, never sent to the browser.
- **All bus routes** are available: `/api/buses` returns every vehicle by default; the map shows all routes with a route filter (multi-select, empty = all).

### 3. Glance

Glance stays v0.8.4 on its LXC. New widgets use `custom-api` (JSON + template)
and `iframe`.

- **Home:** joke of the day; metro strip (4 dots); Grove today (chips + streak);
  next 3 events.
- **Montréal page:** `mtl` map (iframe, full width); metro card; events (14 days);
  Martlet Explore map (iframe, `https://martlet-brown.vercel.app/explore`);
  Montréal news via the built-in `rss` widget (CBC Montréal, Montreal Gazette,
  La Presse).
- **Grove page:** tree (from `tree_svg`), today, week.
- **Joke:** JokeAPI `v2.jokeapi.dev`, `safe-mode`, cached 24 h by Glance.
- Grove's bearer token reaches Glance through the LXC's env file (not committed),
  referenced in `glance.yml` as `${GROVE_GLANCE_TOKEN}`.

## Constraints

- Timezone America/Toronto. Images pinned by SHA. Distroless/nonroot where the
  language allows (Python: a slim nonroot image).
- Homelab golden path (`templates/homelab-service`), Istio gateway, NetworkPolicy
  like Grove's.
- Martlet's Explore page must stay embeddable; if it starts sending
  `X-Frame-Options`, the widget becomes a link.

## Answers and calls after the builder check

Answered by the project:
- **Reachability:** Glance (LXC, Pi-hole DNS, lab CA trusted per `glance.yml`
  notes) calls `https://mtl.lab.home` and `https://grove.lab.home` through the
  Istio gateway, like every other k3s monitor in `glance.yml`. The browser loads
  the iframes from the same hosts. Neither the gateway nor Grove sends
  `X-Frame-Options`/CSP today; Martlet's Explore page sends neither either.
- **`grove-login`** is an Istio `AuthorizationPolicy` (`CUSTOM`, authentik
  ext_authz) in `platform/gateways/authz.yaml`; exclusions are its `notPaths`.
- **Grove spec:** `Grove/docs/superpowers/specs/2026-12-13-grove-design.md`
  (Glance section, phase 5). The shapes below in this doc are binding.

Claude's calls (user may override):
- **Grove auth layering:** in Grove's code, `/api/glance/*` is routed to a bearer
  check *before* the JWT guard; every other `/api/*` needs the verified JWT.
  **Order:** ship and verify the new Grove image (JWT on, bearer on) first; only
  then add `/api/glance/*` to `grove-login`'s `notPaths` in a second Homelab PR.
  At no point is an `/api` path served without a check in Grove itself.
- **Grove shapes:** `today` = `{date, done, total, best_streak, habits:[{name,
  category, color, done}], tree_svg}`; `week` = `{from, to, categories:[{name,
  color, consistency}], tree_svg}`. "Week" = last 7 Toronto days incl. today;
  consistency and streak use the existing `stats` package.
- **Glance features:** v0.8.4 `custom-api` supports `headers`, `cache` and
  `${ENV}` in config. Raw SVG in a template is the risky part: plan Task 1 of
  the Glance PR is a spike; if v0.8.4 escapes it, bump Glance (pinned, deliberate)
  or fall back to an `iframe` of a Grove `/glance/tree` page behind the same bearer.
- **`mtl` code home:** the MTL-Events repo becomes the service: scripts are
  refactored into an importable package (`mtl/`) with the HTTP app; image CI and
  Dockerfile live there (`ghcr.io/blacklotus89898/mtl:<sha>`). Uses
  `gtfs-realtime-bindings` (already in `requirements.txt`).
- **STM access:** Plan step 1 verifies the user's key against both i3
  `etatservice` and GTFS-RT `vehiclePositions` (Martlet uses one key for both).
  Polling is one in-process loop per feed, one replica, so restarts don't multiply
  load. Map colours lines from `/api/metro` status; geometry from static GTFS.
- **Static GTFS:** downloaded at start-up and daily, parsed into memory (metro
  shapes + all bus route shapes, simplified to ~10 m tolerance), zip discarded; no
  volume. Readiness does not wait for it: the map renders buses without route
  lines until it arrives. Memory limit 512Mi.
- **Egress:** the NetworkPolicy is ingress-only, like Grove's; egress stays open.
- **Map tiles:** MapLibre with OpenFreeMap vector tiles
  (`https://tiles.openfreemap.org/styles/positron` light / `dark` style), free,
  no key, no usage cap for personal use. Not `tile.openstreetmap.org`.
- **Grove Glance token:** generated once (`openssl rand -hex 32`) by the user,
  sealed with `kubeseal` into `grove-glance-token`, and written to the Glance
  LXC's env file. One-time manual step with a runbook entry in
  `hosts/glance/README` (or the notes at the bottom of `glance.yml`).
- **Events:** "downtown first" = sorted by start date, ties broken by distance
  from Place-des-Arts; events with no coordinates are listed, not mapped.
- **Bus routes:** all routes (user, 2026-12-13); no default subset.
- **Metrics:** follow Grove's pattern (`VMServiceScrape`, `mtl_*` names).

## Left to the builder

- HTTP framework, cache layout, template markup and exact card design (match
  Glance's dark theme).
- Event "downtown first" ordering (distance from Place-des-Arts is fine).
- Which static-GTFS files to keep in memory.
