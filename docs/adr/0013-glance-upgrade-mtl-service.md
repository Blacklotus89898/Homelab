# ADR 0013 — Glance shows Montréal and Grove through an own `mtl` service and Grove's bearer endpoints

- **Status:** Accepted
- **Date:** 2026-12-13

## Context

Glance (LXC, v0.8.4) is the start page. The operator wants metro status, live
buses, Montréal events, a joke, places and Grove habits there, using the STM
API key they already hold and nothing exposed outside the LAN. Options:
embed Martlet pages (looks bolted on; logged out in frames because of
third-party cookies), have Martlet serve JSON (couples the homelab to a team
repo and its Vercel deploy), or run an own service. Google Maps as the base map
was considered and dropped (billing account and a browser key to manage).

## Decision

- A new `mtl` service on k3s (`https://mtl.lab.home`, golden path), grown from
  the `MTL-Events` repo: `/api/metro` (STM i3 service status), `/api/buses`
  (STM GTFS-RT, all routes), `/api/events` (Données Québec `vmtl-evenements`),
  `/map` (MapLibre + OpenFreeMap tiles, metro coloured by status, bus filter).
  The STM key is a SealedSecret, never sent to a browser.
- Grove serves `/api/glance/today` and `/api/glance/week` with a bearer token;
  they are added to `grove-login`'s `notPaths` only after Grove verifies the JWT
  in-app (Homelab #121).
- Glance gets Montréal and Grove pages via `custom-api` and `iframe` widgets;
  places come from Martlet's public Explore page in an iframe (no Martlet change).
- Full design: `docs/superpowers/specs/2026-12-13-glance-upgrade-design.md`.

## Consequences

- Some STM parsing logic exists twice (Martlet and `mtl`); accepted for independence.
- Glance must hold Grove's bearer token in its LXC env file (manual, documented).
- If Martlet starts sending `X-Frame-Options`/`frame-ancestors`, the places
  widget becomes a link.
- Reopen if STM rate limits or OpenFreeMap terms change, or if Glance v0.8.4
  can't render the inline tree SVG (then upgrade Glance or iframe a Grove page).
