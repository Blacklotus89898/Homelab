# Homelab

[![Validate PR](https://github.com/Blacklotus89898/Homelab/actions/workflows/validate-pr.yaml/badge.svg?branch=main)](https://github.com/Blacklotus89898/Homelab/actions/workflows/validate-pr.yaml)
[![release](https://img.shields.io/github/v/release/Blacklotus89898/Homelab)](https://github.com/Blacklotus89898/Homelab/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![last commit](https://img.shields.io/github/last-commit/Blacklotus89898/Homelab)](https://github.com/Blacklotus89898/Homelab/commits/main)
[![k3s v1.34](https://img.shields.io/badge/k3s-v1.34-FFC61C?logo=k3s)](https://k3s.io)
[![GitOps: ArgoCD](https://img.shields.io/badge/GitOps-ArgoCD-EF7B4D?logo=argo)](bootstrap/root-app.yaml)
[![mesh: Istio ambient](https://img.shields.io/badge/mesh-Istio%20ambient-466BB0?logo=istio)](docs/adr/)

GitOps-managed homelab on k3s: ArgoCD app-of-apps, Istio ambient mesh with a Gateway API front
door (`*.lab.home`), VictoriaMetrics + Grafana, OpenObserve, OTel, [Backstage](backstage/) as the
developer portal and [Petal](https://github.com/Blacklotus89898/Petal) as the pipeline
orchestrator (Petal ADR 0003: **Backstage is the portal, Petal is the orchestrator**). Jenkins and
ARC are retired (ADR 0010).

## Platform repos

This repo is the umbrella: everything that runs is declared here, and the sibling repos ship
images that `services/<name>/` deploys by commit SHA.

| Repo | Role | Deployed by |
|---|---|---|
| **Homelab** (this) | cluster state, GitOps, platform ADRs, Backstage | ArgoCD (root app) |
| [Petal](https://github.com/Blacklotus89898/Petal) | pipeline orchestrator: **builds** | `services/petal` |
| [Tulip](https://github.com/Blacklotus89898/Tulip) | human-approved trading agent: **trades** (paper) | `services/tulip` |
| [Warden](https://github.com/Blacklotus89898/Warden) | read-only alert investigator + status map: **investigates** | `services/warden` |
| [Sprout](https://github.com/Blacklotus89898/Sprout) | language learning (Mandarin first) | `services/sprout` |
| Grove (private) | habits, health and finance in one daily app | `services/grove` |
| [MTL-Events](https://github.com/Blacklotus89898/MTL-Events) | Montréal transit and city events | `services/mtl` |
| Paste (private) | share snippets and files between devices | `services/paste` |
| [Bashboard](https://github.com/Blacklotus89898/Bashboard) | music visualizer you build from parts, with a player in Glance and a media library | `services/bashboard` |
| [Burrow](https://github.com/Blacklotus89898/Burrow) | own browser games: Burrow (dig and build) and Short Fuse (bombs, with bots) | `services/burrow` |
| [DaVinci](https://github.com/Blacklotus89898/DaVinci) | knowledge base (runbooks, solutions) + its MCP server: **remembers** | workstation MCP; Warden reads its `docs/` |
| [tether](https://github.com/Blacklotus89898/tether) (private) | laptop thin client: WireGuard, Proxmox dev VMs, SSH / VS Code / tmux: **connects** | runs on laptops; scoped PVE token (ROADMAP 2026-11-24) |

```mermaid
flowchart LR
  subgraph GH["GitHub"]
    HL[Homelab]
    PE[Petal]
    TU[Tulip]
    WA[Warden]
    DV[DaVinci]
  end
  GHCR[(ghcr.io images)]
  subgraph K3S["k3s cluster"]
    AR[ArgoCD]
    PEs[petal]
    TUs[tulip]
    WAs[warden]
  end
  PE & TU & WA -->|CI builds :sha| GHCR
  HL -->|sync| AR
  AR --> PEs & TUs & WAs
  GHCR -.->|pulled| PEs & TUs & WAs
  DV -.->|git-synced KB| WAs
  AR --> BBX[blackbox-exporter]
  BBX -->|public-sites| CF["Cloudflare Workers<br/>home and portfolio"]
  AM[alertmanager] -->|webhook| WAs
```

Where docs live: platform decisions in [`docs/adr/`](docs/adr/README.md); a sibling's own
decisions in that repo's `docs/adr/` (numbering is per repo); runbooks and incident knowledge in
DaVinci `docs/`; per-service operating notes in `services/*/docs/` (TechDocs).

## Screenshots

[Petal](https://github.com/Blacklotus89898/Petal) runs this repo's nightly validation and the
sibling repos' pipelines; [Warden](https://github.com/Blacklotus89898/Warden) maps the platform
and investigates alerts.

![Petal console: pipeline cards with pass/fail history and the run table](https://raw.githubusercontent.com/Blacklotus89898/Petal/main/docs/images/petal-console.png)

![Warden status map: front doors, nodes and namespaces (demo data)](https://raw.githubusercontent.com/Blacklotus89898/Warden/main/docs/images/map.png)

## Documentation

| Doc | What it answers |
|---|---|
| [docs/overview.md](docs/overview.md) | What this platform is for — goals, constraints, non-goals, principles (start here) |
| [docs/architecture.md](docs/architecture.md) | How it fits together — cluster, GitOps flow, sync waves, CI/CD, observability, network, secrets (diagrams) |
| [docs/adr/](docs/adr/README.md) | Why it is the way it is — architecture decision records |
| [docs/bootstrap.md](docs/bootstrap.md) | How to rebuild it from scratch — ordered procedure + everything git cannot restore |
| [docs/ROADMAP.md](docs/ROADMAP.md) | What's done, what's next, and the running decision log |
| `services/*/docs/` | Per-service TechDocs (rendered in Backstage) |

## Cluster

| Node | Role | IP |
|---|---|---|
| debian | control-plane (SchedulingDisabled) | 192.168.0.112 |
| k3s-worker-01 | worker | 192.168.0.108 |

- k3s v1.34.5+k3s1
- StorageClass: `local-path`
- CNI binary path: `/var/lib/rancher/k3s/data/cni` (not `/opt/cni/bin`)
- CNI config path: `/var/lib/rancher/k3s/agent/etc/cni/net.d`

## Service URLs

**Front door (ADR 0009):** the web services below are served by the Istio
gateway at `https://<name>.lab.home` (TLS, local CA; `http://` 301s to https) — `argocd`, `grafana`, `kavita`,
`linkding`, `audiobookshelf`, `uptime`, `ntfy`, `opencost`, `openobserve`, `backstage`,
`petal`, `auth`, and the services in the table's last rows, which have no other web address
(Tulip also has NodePort 30995). Needs the Pi-hole wildcard (`docs/bootstrap.md` ledger) and the CA trusted
once per device: `kubectl -n cert-manager get secret lab-root-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > lab-root-ca.crt`.
traefik is disabled (2026-10-22) — the gateway owns 80/443 via k3s ServiceLB. The raw
NodePorts (listed under Known issues) still work but are legacy; prefer the hostnames.

| Service | URL | Notes |
|---|---|---|
| ArgoCD | https://argocd.lab.home | admin / see argocd secret |
| Backstage | https://backstage.lab.home | GitHub OAuth |
| OpenObserve | https://openobserve.lab.home | creds: `kubectl -n openobserve get secret openobserve-auth -o jsonpath='{.data.password}' \| base64 -d` (rotation pending — see [Sealed Secrets](#sealed-secrets)) |
| Kavita | https://kavita.lab.home | ns: kavita; hostPath /mnt/smb_storage (VirtioFS) |
| Linkding | https://linkding.lab.home | ns: linkding; data in PVC linkding-pvc |
| Petal | https://petal.lab.home | ns: petal; pipeline orchestrator (step-runner via DinD sidecar) |
| Audiobookshelf | https://audiobookshelf.lab.home | ns: audiobookshelf |
| Authentik | https://auth.lab.home | GitOps-managed since 2026-10-01 (services/authentik/) |
| Grafana | https://grafana.lab.home | ns: monitoring; admin creds in SealedSecret `grafana-admin-credentials` |
| ntfy | https://ntfy.lab.home | push alerts; the phone app uses https://ntfy.lab.blacklotus89898.ca; topic `homelab-alerts`; reading needs the `phone` login |
| uptime-kuma | https://uptime.lab.home | external prober |
| OpenCost | https://opencost.lab.home | cost view; reads vmsingle as its Prometheus |
| Warden | https://warden.lab.blacklotus89898.ca (`warden.lab.home` redirects, open pages kept for probes) | gateway only; `/` → `/map`. LAN-open: `/map`, `/services`, `/health`; `/console` behind authentik. `/investigations`, `/metrics` stay in-cluster |
| Tulip | https://tulip.lab.home | gateway only; `/` → `/charts`. Also `/scorecard`; `/approve/…` and `/killswitch` are the operator's (Tulip ADR 0002) |
| Sprout | https://sprout.lab.home | language learning (Mandarin first) |
| Grove | https://grove.lab.blacklotus89898.ca (`grove.lab.home` redirects) | habits, health, finance; authentik login |
| mtl | https://mtl.lab.home | Montréal transit and events; no login |
| Paste | https://paste.lab.home | snippets and files; authentik login, except `/raw/<id>` links |
| Bashboard | https://bashboard.lab.blacklotus89898.ca | music visualizer and player; open on the LAN, authentik login to upload or delete |
| Budget | https://budget.lab.home | expenses and wishlist (Actual Budget); signs in with authentik itself |
| Koillection | https://collections.lab.home | catalogue of favourites (movies, music, restaurants, places); authentik login, then a Koillection account |
| Glance | https://glance.lab.blacklotus89898.ca | the start page; authentik login; trusted certificate (`glance.lab.home` redirects). The old copy at http://glance.home:8080 runs until it is switched off |
| Element | https://element.lab.home | the chat in a browser (Element Web); signs in with the Matrix account |
| RomM | https://games.lab.home | retro games; authentik login, then a RomM account |
| Karaoke | https://karaoke.lab.blacklotus89898.ca | Chinese karaoke with pinyin (Nightingale); authentik login |
| Luanti | `luanti.lab.home`, UDP port 30000 | multiplayer game server; join from the Luanti app, with its own accounts |
| Burrow | https://burrow.lab.home | own browser games (Burrow, Short Fuse) for up to 8; shared join password. Friends on WireGuard use http://192.168.0.108:30010 |
| Chat | https://chat.blacklotus89898.ca:30020 | private messages for family and friends (Matrix); use it from the Element X app, at home or over WireGuard |
| Public websites | https://blacklotus89898.ca, https://portfolio.blacklotus89898.ca | startup site and portfolio; hosted on Cloudflare, not in this cluster (repo `lotus-sites`). [Probe configuration](infrastructure/blackbox-exporter/vmprobe-public-sites.yaml) · [Site source](https://github.com/Blacklotus89898/lotus-sites) |
| OpenCanary | `192.168.0.108`, ports 21, 23, 2222, 3306, 3389, 5900, 6379, 8080 | decoy, not a real service: connecting sends a push to ntfy topic `security` |
| lan-watch | no port | pushes to ntfy topic `security` when an unknown device joins the LAN |
| dns-watch | no port | pushes to ntfy topic `security` when a device looks up a known dangerous site (needs Pi-hole) |
| login-watch | no port | pushes to ntfy topic `security` about failed and unusual logins: SSH on both nodes, SSH and web on Proxmox (after its token is set) |

## Bootstrap / rebuild

The full ordered procedure — Proxmox VMs, node config (`bootstrap/nodes/`), k3s, **restoring
the sealed-secrets keyring before ArgoCD**, ArgoCD install, `bootstrap/root-app.yaml` — and the
ledger of everything git cannot restore live in **[docs/bootstrap.md](docs/bootstrap.md)**.
After that, everything is `git push` → ArgoCD auto-sync. ArgoCD UI: https://argocd.lab.home
(the CLI still uses the NodePort — k3s 1.34 port-forward is unreliable here): `argocd login 192.168.0.108:31991 --insecure`.

---

## Directory layout

```
bootstrap/          # Manual one-time apply — root app-of-apps
apps/               # One ArgoCD Application per app (application.yaml, values.yaml for Helm charts)
services/           # Manifests and TechDocs per service (deployment, route, network policy, probes, docs/)
infrastructure/     # Cluster-level manifests: namespaces, cron jobs (heartbeat, pod-cleanup, node-prune,
                    # kube-bench), monitoring, RBAC
platform/           # Shared platform config
  observability/    # OTel collector CR
  gateways/         # Istio Gateway API front door: local CA, *.lab.home Gateway, HTTPRoutes (ADR 0009)
catalog/            # Backstage software catalog entities
  all.yaml          # Index of every entity (live Backstage loads components/*.yaml)
  homelab-system.yaml
  users.yaml
  apis.yaml         # API entities
  components/       # One file per service
policies/           # Kyverno policies, enforced in CI
templates/          # Backstage scaffolder templates
environments/       # Staging overlays
hosts/              # Things outside the cluster: Glance, Pi-hole, Proxmox VM specs
tools/              # Operator tooling
docs/               # Architecture, ADRs, guides, runbooks, roadmap
archive/            # Retired config (Jenkins, ARC)
```

---

## Sync wave order

| Wave | What |
|---|---|
| -10 | ArgoCD self-management |
| -5  | Namespaces |
| -4  | Sealed Secrets, cert-manager, Gateway API CRDs |
| -3  | Istio (ambient umbrella chart), cluster-dns, victoria-metrics-infra |
| -2  | Istio gateway, OTel operator, VictoriaMetrics |
| -1  | OpenObserve, ntfy, uptime-kuma, heartbeat, argo-rollouts, pod-cleanup |
|  0  | Gateways (routes, login), observability, opencost, authentik, petal, tulip, warden, kavita, linkding, audiobookshelf, backstage-k8s-rbac, blackbox-exporter, kube-bench, node-prune, staging-overlays (ApplicationSet) |
|  1  | Backstage, sprout, grove, mtl, paste, romm, luanti, burrow, opencanary, lan-watch, dns-watch, login-watch, chat, budget, koillection, glance, element, bashboard, karaoke |

---

## Istio ambient — k3s specific fixes

The default Istio values do not work on k3s. Required overrides in `apps/istio/values.yaml`:

```yaml
cni:
  cniConfDir: /var/lib/rancher/k3s/agent/etc/cni/net.d
  cniBinDir: /var/lib/rancher/k3s/data/cni
```

**If pods get stuck in `FailedCreatePodSandBox`:** the Istio CNI binary is missing from the k3s path. Fix manually on each node:

```bash
cp /opt/cni/bin/istio-cni /var/lib/rancher/k3s/data/cni/
ssh k3s-worker-01 "sudo cp /opt/cni/bin/istio-cni /var/lib/rancher/k3s/data/cni/"
```

**Namespaces enrolled in the ambient mesh** (see `infrastructure/namespaces/namespaces.yaml`):
- `monitoring` — OTel collector
- `openobserve`
- `homelab`
- `kavita`
- `linkding`
- `audiobookshelf`
- `backstage`

**Namespaces NOT in the mesh (intentional):**
- `petal` — NodePort access + DinD sidecar (mesh interference with Docker builds)
- every other service namespace (`warden`, `tulip`, `sprout`, `grove`, `mtl`, `paste`, `romm`, `luanti`, `burrow`, `opencanary`, `lan-watch`, `dns-watch`, `login-watch`, `chat`, `budget`, `koillection`, `glance`, `element`, `bashboard`, `karaoke`): not enrolled

---

## OpenObserve

- Deployed as plain StatefulSet (not Helm chart) — the Helm chart requires CloudNativePG in cluster mode and does not support SQLite single-node mode
- Single-node SQLite mode (`ZO_META_STORE=sqlite`)
- 20Gi PVC, 3-day retention (cut from 30d on 2026-10-15; v0.14.6 panics at boot below a 3-day floor)
- ⚠️ **Open security item:** credential literals still live in `infrastructure/openobserve/secret.yaml` and the OTel collector's `OO_AUTH` env (both predate the repo going public). Fetch the current password with `kubectl -n openobserve get secret openobserve-auth -o jsonpath='{.data.password}' | base64 -d`; the fix — rotate the password, seal both spots, drop the literals — is tracked in `docs/ROADMAP.md`

To update the OTel auth token after a password change:
```bash
echo -n "admin@homelab.local:NEWPASSWORD" | base64
# Update OO_AUTH value in platform/observability/otel-collector.yaml
```

---

## Backstage

- Helm chart: `backstage/backstage` v2.8.2
- Backstage platform: `1.53.0` (new declarative frontend system)
- Custom image built via CI: `ghcr.io/blacklotus89898/backstage:<commit-sha>` — deployments pin to immutable sha tags, never `:latest`. Bump the tag in `apps/backstage/values.yaml` after each CI build.
- CSP fix required for plain HTTP: `backend.csp.upgrade-insecure-requests: false`
- Auth: **GitHub OAuth** — no guest login: `guest: {}` is left over in `backstage/app-config.production.yaml`, but the backend does not load the guest module (issue #2)
- Software catalog loaded through a **static wildcard location** (`catalog/components/*.yaml`, set in `apps/backstage/values.yaml`), so a new file there is enough — GitHub org auto-discovery was removed 2026-10-14 (it swept 62 repos and its `catalogPath` glob never expanded)

### Installed plugins

| Plugin | Purpose | Status |
|---|---|---|
| `@backstage/plugin-kubernetes` | k3s cluster pod/resource view per entity | ✅ |
| `@backstage/plugin-home` | Home page at `/home` | ✅ |
| `@backstage/plugin-techdocs` | Docs per service | ✅ |
| `@roadiehq/backstage-plugin-argo-cd` | ArgoCD sync/health tab per entity | ✅ |
| `@backstage/plugin-catalog-backend-module-github` | Org auto-discovery — **removed 2026-10-14**, replaced by the static wildcard catalog location | ➖ |
| `@backstage/plugin-notifications` + signals | Real-time notifications | ✅ |
| `@backstage/plugin-github-actions` | CI workflow runs per entity | ⏳ pending — v0.6.16 has no `/alpha` export |

### ArgoCD integration

- Proxy configured at `/argocd/api` → `argocd-server.argocd.svc.cluster.local`
- Auth token stored in `backstage-argocd-token` SealedSecret (namespace: `backstage`)
- Add `argocd/app-name: <app>` annotation to any catalog entity to get the ArgoCD tab
- To regenerate the token:
  ```bash
  argocd login 192.168.0.108:31991 --username admin --password <pass> --insecure
  # Ensure apiKey capability is enabled:
  kubectl -n argocd patch configmap argocd-cm --patch '{"data":{"accounts.admin":"apiKey,login"}}'
  argocd account generate-token --account admin
  # Re-seal and commit infrastructure/backstage-k8s-rbac/sealed-argocd-token.yaml
  ```

### Upgrading Backstage

1. Update `backstage.json` version and run `yarn install`
2. Rebuild and push image via CI, then pin the new commit-sha tag in `apps/backstage/values.yaml`
3. PostgreSQL PVC: the old "must wipe on every upgrade" note was a pre-canary-era workaround and is **retired** — the Argo Rollouts canary flow (see `docs/architecture.md` § Observability) assumes catalog state persists across upgrades. Dropping the PVC is a deliberate full reset, not an upgrade step:
   ```bash
   # deliberate reset ONLY:
   kubectl delete pod -n backstage backstage-postgresql-0
   kubectl delete pvc data-backstage-postgresql-0 -n backstage
   ```

---

## Petal

**Petal** (`github.com/Blacklotus89898/Petal`) is the pipeline orchestrator: a Go control plane that schedules, deduplicates, records, and reports CI/CD pipeline runs. Pipelines are repo-native YAML (`.petal/pipelines/*.yaml` in the target repo) executed by Petal's first-party step-runner as plain Docker containers — *Petal decides and remembers; Docker runs; YAML describes* (Petal ADR 0002, which superseded the original Dagger-engine design after vfs/extraction pain in this cluster). Decision log lives in the Petal repo (`docs/adr/`).

> **Division of labor (Petal ADR 0003):** Backstage is the portal (catalog, TechDocs, visibility); Petal is the orchestrator (pipeline runs). They run alongside each other by design — this is not a replacement pending cutover.

### Deployment (this repo)

- Manifests: `services/petal/` (deployment, service, PVC, LimitRange) + `apps/petal/application.yaml`; namespace `petal` (excluded from Istio ambient)
- URL: https://petal.lab.home (NodePort 30990 still works)
- One pod, three containers:

```mermaid
flowchart LR
  subgraph pod["pod: petal"]
    P["petal<br/>API + UI + scheduler + step-runner<br/>+ SQLite/logs on PVC"]
    D["petal-dind:27.5.1<br/>privileged sidecar<br/>(fuse-overlayfs driver)"]
    G["git-sync<br/>Petal repo to /git/repo"]
    S["step containers<br/>(sibling containers inside DinD,<br/>one per pipeline step)"]
  end
  P -- "DOCKER_HOST=tcp://127.0.0.1:2375" --> D
  D --- S
  G --> P
```

- Step containers are **plain siblings in the DinD sidecar** — petal talks the Docker Engine API to the sidecar daemon and creates one container per pipeline step (`/src` bind-mounted from a per-run workspace snapshot under the data PVC). Same DinD pattern as the ARC runners; no engine, no SDK.
- `--storage-driver=fuse-overlayfs` (custom `petal-dind` image, built by `build-petal-dind.yaml`): dockerd rejects overlay2-on-overlay, and the `vfs` fallback deep-copies every layer — a 646MB image ballooned past 8Gi and evicted the pod back when the Dagger engine ran here. fuse-overlayfs layers properly on any fs.
- `strategy: Recreate` — SQLite on an RWO PVC means exactly one replica.
- LimitRange max 2 CPU / 3Gi — sized for the DinD sidecar's build layers.

### Image builds (Petal repo CI)

`build-petal.yaml` in the Petal repo mirrors `build-backstage.yaml`: go test → buildx → `ghcr.io/blacklotus89898/petal:{latest,<sha>}` → Trivy scan. The deployment is **pinned to an immutable `<sha>` tag** (`IfNotPresent`, since 2026-10-21) so a bad push can't self-deploy and ArgoCD history maps to known images. Upgrade flow: push Petal → CI builds `:<sha>` → bump the tag in `services/petal/deployment.yaml`. Mutating API routes require `PETAL_API_TOKEN` (SealedSecret `petal-api-token`, also sealed for the `backstage` ns).

**One-time after the first CI run:** ghcr packages are created **private** — make the package public (GitHub → your profile → Packages → `petal` → Package settings → Change visibility), or pods fail with `ImagePullBackOff`. Same as the Backstage package.

### First-run verification

```bash
kubectl -n petal logs deploy/petal -c petal --tail=5
kubectl -n petal exec deploy/petal -c dind -- docker ps   # step containers appear during pipeline runs
```

Then open the UI and trigger the `docker-image` pipeline — the dogfood build (Petal builds Petal) running on the cluster's own Docker daemon.

---

## Onboarding a new service

Step-by-step, from how Tulip was onboarded: [docs/guides/onboarding-a-service.md](docs/guides/onboarding-a-service.md)
(service-repo readiness → golden-path template → what the template can't know →
merge → Claude Code MCP wiring).

---

## Retired CI: Jenkins and ARC

Jenkins and the ARC self-hosted runners were retired on 2026-10-23 ([ADR 0010](docs/adr/0010-retire-jenkins-and-arc.md)):
CI is GitHub-hosted Actions for repo CI and Petal for pipelines that need the cluster. Both are
kept in git under `archive/apps/` (tag `retired/jenkins-arc-2026-10-23` = last running state) with
step-by-step reactivation runbooks: [Jenkins](docs/runbooks/reactivate-jenkins.md),
[ARC](docs/runbooks/reactivate-arc.md).

---

## Heartbeat (dead-man switch)

See [ADR 0004](docs/adr/0004-dead-man-switch-push-heartbeat.md); the CronJob lives in
`infrastructure/heartbeat/` (ns `heartbeat`).

### Rotating a credential

Double-click `tools/rotate/rotate.cmd` (or run `bash tools/rotate/rotate.sh`). The menu shows
each script's code before you run it. A script gets the new value, checks it, seals it,
updates the date in Warden's calendar and opens a PR. Nothing changes in the cluster until you
merge. `DRY_RUN=1` shows the change without a PR. Needs `fzf`, `jq`, `kubeseal`, `gh`, `kubectl`
access, and `bat` for colours.

To add one, copy `tools/rotate/heartbeat-github-pat.sh`, name it after the entry in
`services/warden/credentials.yaml`, and describe it on line 2. Never write a value in a script:
this repo is public.

### Rotating the heartbeat PAT

The dead-man switch (`infrastructure/heartbeat`, ns `heartbeat`) pushes to the
`heartbeat` branch with a **classic PAT, scope `repo`** (fine-grained tokens were
rejected — ROADMAP 2026-10-15). Run `heartbeat-github-pat.sh` from the menu above.

---

## Releases and changelog

Releases are automatic: every Monday `.github/workflows/auto-release.yml` tags the next
`vX.Y.Z` from the conventional commits since the last tag (`feat:` → minor, breaking → major,
anything else → patch) and publishes a GitHub Release with grouped notes. Weeks with no
commits are skipped; run it from the Actions tab to release sooner. Never hand-tag.

---

## Sealed Secrets

Controller runs in `sealed-secrets` namespace. To seal a secret:

```bash
# Install kubeseal CLI (match controller version)
curl -sL https://github.com/bitnami-labs/sealed-secrets/releases/download/v0.27.3/kubeseal-0.27.3-linux-amd64.tar.gz \
  | tar -xz kubeseal && sudo mv kubeseal /usr/local/bin/

# Seal a secret (controller runs in sealed-secrets namespace)
kubectl create secret generic my-secret -n my-namespace \
  --from-literal=key=value \
  --dry-run=client -o yaml \
  | kubeseal \
    --controller-name sealed-secrets-controller \
    --controller-namespace sealed-secrets \
    --format yaml \
  > infrastructure/my-service/sealed-secret.yaml
```

**⚠️ Open security item (2026-10-21):** this repo is public, and `infrastructure/openobserve/secret.yaml` + the OTel collector's `OO_AUTH` env still carry credential literals — leftovers from before the repo went public. Doc-side copies have been redacted; the real fix is **rotate the OpenObserve password → seal both spots → remove the literals** (a cluster change, tracked in `docs/ROADMAP.md`). The old values remain in git history either way, which is why rotation — not a history rewrite — is the fix.

---

## Known issues / workarounds

| Issue | Workaround |
|---|---|
| k3s 1.34 port-forward dies | Use NodePort services instead |
| ArgoCD CLI needs `--insecure` | `argocd login <ip>:<port> --insecure` (TLS not yet configured) |
| Istio CNI binary not in k3s path | Copy binary manually; fixed in `cniBinDir` values |
| OpenObserve Helm chart requires CloudNativePG | Use plain StatefulSet with `ZO_META_STORE=sqlite` |
| Backstage `upgrade-insecure-requests` CSP | Disabled in `backend.csp` config (required for plain HTTP NodePort) |
| NodePort conflicts | Check `kubectl get svc -A` before assigning. In use (live-verified 2026-12-15): 30000/UDP luanti, 30010 burrow (friends), 30020 chat, 30030 audiobookshelf, 30050 kavita, 30080 authentik, 30090 linkding, 30131/30233/30328 istio-gateway (legacy NodePorts of the LoadBalancer on 80/443), 30300 grafana, 30320 uptime-kuma, 30330/31189/31744 opencost (31189/31744 auto-assigned), 30443 argocd https, 30500/32365 openobserve, 30900 backstage, 30990 petal, 30995 tulip, 31991 argocd http |
| Kavita sees empty /mnt/smb_storage after VM restart | VirtioFS mount drops on reboot — add to /etc/fstab on k3s-worker-01: `smb_storage /mnt/smb_storage virtiofs defaults 0 0` |
| Petal pod `ImagePullBackOff` | ghcr package still private — make `ghcr.io/blacklotus89898/petal` public (see Petal section) |
| Petal step images pull slowly on first run | DinD uses fuse-overlayfs (overlay2-on-overlay is rejected; `vfs` deep-copies every layer) — first pull is slow, the PVC-backed layer cache makes repeats fast |

---

## Adding a new service

Follow [docs/guides/onboarding-a-service.md](docs/guides/onboarding-a-service.md). In short: `apps/<name>/`,
`services/<name>/` and `catalog/components/<name>.yaml` in one PR, then merge. Update the service table
above, [docs/overview.md](docs/overview.md) and the [fleet scorecard](services/homelab-platform/docs/index.md) too.

---

## Enrolling a service in the Istio ambient mesh

Add the label to its namespace in `infrastructure/namespaces/namespaces.yaml`:

```yaml
metadata:
  labels:
    istio.io/dataplane-mode: ambient
```

Note: services accessed via plain HTTP NodePort (like Backstage) must NOT be enrolled.
