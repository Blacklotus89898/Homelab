# paste

Move a command, a snippet or a file from one device to another:
<https://paste.lab.home>. It runs [MicroBin](https://github.com/szabodanika/microbin),
on the home network or over WireGuard only.

## Limits

| What | Value |
|---|---|
| Expiry | 24 hours by default, 1 week at most |
| File size | 256 MB, or 32 MB on a password-protected paste |
| Backup | none: pastes are temporary |

Use Nextcloud for anything larger or permanent. The volume's 5Gi is not
enforced (`local-path`), so these limits are what protects the worker's disk.

## From a terminal

Create an app password in authentik (Settings → Tokens and App passwords), then
add one line to `~/.netrc` and run `chmod 600 ~/.netrc`:

```text
machine paste.lab.home login <authentik user> password <app password>
```

```bash
curl -n https://paste.lab.home/raw/<id>
```

On a machine that does not trust the lab CA, install the CA first rather than
using `-k`: `-k` would send the app password to whoever answers.

## Login

| Path | Who gets in |
|---|---|
| `/static/logo.png` | anyone on the LAN (uptime probe) |
| `/outpost.goauthentik.io/*` | routed to authentik (login callback) |
| everything else, `/raw/*` included | authentik login (`paste-login`, `platform/gateways/authz.yaml`) |

**Do not open `/raw/*`.** MicroBin 2.1.4 paste IDs are 16-bit (65,536 values),
so anyone on the network could try them all in minutes. Its hash IDs option
does not help: the hash has no salt.

MicroBin checks no login itself. `networkpolicy.yaml` therefore lets only the
gateway, blackbox-exporter and the cleanup job reach the pod.

## Authentik setup (once)

1. Applications → Providers → Create → **Proxy Provider**: name `paste`,
   **Forward auth (single application)**, external host
   `https://paste.lab.home`, token validity `days=30`. Turn **Intercept header
   authentication** on (terminal login). Leave **Unauthenticated Paths** empty.
2. Applications → Create: name and slug `paste`, provider `paste`. Bindings:
   your user only.
3. Outposts → **authentik Embedded Outpost** → edit → add `paste`.

Until this is done, authentik answers for a host it does not know and the app
cannot be reached.

## Cleanup

MicroBin has no timer. It removes expired pastes when someone requests `/list`,
`/raw`, `/upload` or `/file`, and the `paste-cleanup` CronJob requests `/list`
every night. An expired paste is unreadable at once; its file goes within a day.

**The same sweep deletes uploads still in progress.** Never point a probe or a
monitor at those paths, and don't browse pastes during a large upload.

## Operations

```bash
kubectl -n argocd get app paste          # Synced / Healthy
kubectl -n paste get pods,pvc,cronjob
kubectl -n paste logs deploy/paste
```

- **Upgrade:** bump the tag and digest in `deployment.yaml` in a PR. Read the
  release notes for new network calls and new public paths first.
- **Admin page:** `/admin`, user `admin`, password in the `paste-admin` secret.
