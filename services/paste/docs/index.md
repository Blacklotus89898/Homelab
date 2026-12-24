# paste

Move a command, a snippet or a file from one device to another:
<https://paste.lab.blacklotus89898.ca>, on the home network or over WireGuard only.
Source: [Blacklotus89898/Paste](https://github.com/Blacklotus89898/Paste).

## Limits

| What | Value |
|---|---|
| Expiry | 1 hour, 1 day (default) or 1 week |
| One paste | 256 MB, text and files together |
| All pastes | 4 GB; after that, new ones are refused |
| Backup | none: pastes are temporary |

Use Nextcloud for anything larger or permanent. The volume's 5Gi is not
enforced (`local-path`), so `-max-total` is what protects the worker's disk.

## From a terminal

To upload, create an app password in authentik (Settings → Tokens and App
passwords), then add one line to `~/.netrc` (`_netrc` on Windows) and run
`chmod 600 ~/.netrc`:

```text
machine paste.lab.blacklotus89898.ca login <authentik user> password <app password>
```

```bash
curl -n -F file=@app.log https://paste.lab.blacklotus89898.ca/api/pastes       # prints the link
dmesg | curl -n -F 'text=<-' https://paste.lab.blacklotus89898.ca/api/pastes
curl -n -F file=@a.zip -F keep=1w https://paste.lab.blacklotus89898.ca/api/pastes
curl -OJ https://paste.lab.blacklotus89898.ca/raw/<id>                         # no login needed
```

On a machine that does not trust the lab CA, install the CA first rather than
using `-k`: `-k` would send the app password to whoever answers.

## Login

| Path | Who gets in |
|---|---|
| `/raw/<id>` | anyone on the LAN or WireGuard **with the link** |
| `/health`, `/metrics` | anyone on the LAN or WireGuard; counts only |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |
| everything else: page, list, save, delete | authentik login (`paste-login`, `platform/gateways/authz.yaml`) |

A link holds a 128-bit random ID, so it can't be guessed, but whoever has it can
read that paste until it expires. Delete the paste to end it early.

The app checks no login itself. `networkpolicy.yaml` therefore lets only the
gateway, blackbox-exporter and vmagent reach the pod.

## Authentik setup (once)

1. Applications → Providers → Create → **Proxy Provider**: name `paste`,
   **Forward auth (single application)**, external host
   `https://paste.lab.blacklotus89898.ca`, token validity `days=30`. Turn **Intercept header
   authentication** on (terminal login). Leave **Unauthenticated Paths** empty.
2. Applications → Create: name and slug `paste`, provider `paste`. Bindings:
   your user only.
3. Outposts → **authentik Embedded Outpost** → edit → add `paste`.

Until this is done, authentik answers for a host it does not know and the page
cannot be reached.

## Operations

```bash
kubectl -n argocd get app paste          # Synced / Healthy
kubectl -n paste get pods,pvc
kubectl -n paste logs deploy/paste
```

- **Upgrade:** a push to `main` in the Paste repo builds
  `ghcr.io/blacklotus89898/paste:<commit-sha>`; set that SHA in
  `deployment.yaml` in a PR.
- **Storage full:** delete pastes on the page. Expired ones go within a minute.
- **Metrics:** `paste_pastes`, `paste_bytes`, `paste_limit_bytes`,
  `paste_created_total`, `paste_refused_total`.
