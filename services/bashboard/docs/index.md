# bashboard

A music visualizer you build from parts: <https://bashboard.lab.blacklotus89898.ca>, on the home
network or over WireGuard. A small player version, `/embed`, is on Glance's Music page.

## Use it

- **Play a file from this device:** Media, then *Add a song, MP4 or MIDI*. It stays in the browser.
- **Visualizer:** *Full screen* fills the display and keeps mixing the look by itself (M mixes, Esc leaves).
- **Put files on the homelab:** Library, then upload. Songs (mp3, wav, m4a, flac, ogg), video (mp4,
  webm, mov), MIDI and pictures. An MP4 plays its own sound and picture.
- **MIDI:** a `.mid` file is played on a built-in piano. Any song can also be played as piano, or
  saved as a `.mid`; those notes are picked out by ear, so dense mixes come out rough.
- **Change what Glance shows:** make a look, then Library, *Save look to homelab*, name `glance`.
  Another look on another tile: `/embed?look=<name>`.

## Login

| Path | Who gets in |
|---|---|
| `/`, `/embed`, `/media/*`, `/api/library` | anyone on the LAN or WireGuard: they can see and play the library |
| `/health`, `/metrics` | same (probes, scraping: counts only) |
| `/login`, `/api/edit/*` (upload, delete, save a look) | authentik login (`bashboard-login`, `platform/gateways/authz.yaml`) |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |

`server.py` also refuses every `/api/edit/` call without the `X-Authentik-Username` header, so a
missing policy blocks changes instead of opening them. To make playing private too, change the
policy's `paths` to `["/*"]` with `notPaths` for `/health`, `/metrics` and the outpost.

The provider and application are in `services/authentik/app-logins.yaml` (a blueprint the worker
applies within the hour). Until then, uploading fails and everything else works.

## Limits and data

300 MB per file and 2 GB in all (`deployment.yaml`). Everything is on the volume `bashboard-data`
and is **not backed up**: keep the originals.

## Operate

```sh
kubectl -n argocd get app bashboard          # Synced / Healthy
kubectl -n bashboard logs deploy/bashboard   # uploads, refusals
```

- **Upgrade:** the app is its own repo, [Bashboard](https://github.com/Blacklotus89898/Bashboard).
  A push to its `main` builds and scans `ghcr.io/blacklotus89898/bashboard:<commit-sha>`. Check that it
  is green for that commit, then bump the image in `deployment.yaml`.
- **Metrics:** `bashboard_library_files`, `bashboard_library_bytes`, `bashboard_uploads_total`,
  `bashboard_refused_total`, `bashboard_build_info`. Alerts: the shared front-door alerts.
- **"The library is full":** delete files in the Library tab, or raise `MAX_TOTAL_MB` if the worker's disk allows.
- **Glance shows an empty frame:** its address must be in `FRAME_ANCESTORS`.
- Never set `OPEN_EDIT` here: it turns the login check off.
