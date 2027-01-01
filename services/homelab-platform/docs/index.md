# homelab-platform

The Homelab GitOps platform repo - the code that drives this cluster. This page is the
fleet-wide scorecard rollup; each service's own TechDocs page carries its details.

## Fleet scorecard (2026-12-17)

| Service | Image pinned | SLO | Recovery | URL |
|---|---|---|---|---|
| argocd | chart `10.2.1` | yes | git | :31991 |
| audiobookshelf | digest-only | no (suspended) | git | :30030 |
| authentik | digest | yes | git | https://auth.lab.home |
| backstage | CI sha tag | yes | git | https://backstage.lab.home |
| budget | `26.12.0-alpine` + digest | yes | git + nightly copy on the media share | https://budget.lab.home |
| burrow | commit-sha tag | yes | git | https://burrow.lab.home, http://192.168.0.108:30010 |
| chat | `v1.167.0` + digest | yes | git + nightly copy on the media share | https://chat.blacklotus89898.ca:30020 |
| grove | commit-sha tag | yes | git + nightly copy on the media share | https://grove.lab.blacklotus89898.ca |
| koillection | `1.9.1` + digest | yes | git + nightly copy on the media share | https://collections.lab.blacklotus89898.ca |
| element | `v1.12.38` + digest | yes | git (keys: in each browser) | https://element.lab.home |
| glance | `v0.8.8` tag | yes | git (Tasks and Wishlist boxes: in each browser) | https://glance.lab.blacklotus89898.ca |
| heartbeat | `alpine/git:2.54.0` | n/a (is the dead-man switch) | git | - |
| jenkins | retired 2026-10-23 (ADR 0010) | - | git (`archive/apps/`) | - |
| kavita | `0.9.1` + digest | yes | git | :30050 |
| linkding | `1.47.0` + digest | yes | git | :30090 |
| lotus-home, lotus-portfolio | n/a (Cloudflare, not in the cluster) | yes | git (repo `lotus-sites`) | https://blacklotus89898.ca, https://portfolio.blacklotus89898.ca |
| luanti | `5.18.1` + digest | yes (server process, not the UDP path) | git + nightly copy on the media share | `luanti.lab.home:30000` (UDP) |
| monitoring-stack | chart `0.95.0` | yes (grafana) | git | https://grafana.lab.home |
| mtl | commit-sha tag | yes | git | https://mtl.lab.home |
| ntfy | `v2.28.0` | yes | git | https://ntfy.lab.home |
| opencanary | digest | no (a probe would be an alert) | git | decoy ports on 192.168.0.108 |
| lan-watch | digest | no (no page to probe) | git | host network, no port |
| dns-watch | digest | no (no page to probe) | git | reads Pi-hole, no port |
| login-watch | digest | no (no page to probe) | git | reads the SSH logs, no port |
| opencost | chart `2.5.32` | yes | git | https://opencost.lab.home |
| openobserve | `v0.14.6` | no | git | :30500 |
| paste | commit-sha tag | yes | git | https://paste.lab.blacklotus89898.ca |
| bashboard | commit-sha tag | yes | git (library not backed up) | https://bashboard.lab.blacklotus89898.ca |
| petal | commit-sha tag | yes | git | :30990 |
| karaoke | `1.5.0` + digest | yes | git (songs and scores not backed up) | https://karaoke.lab.blacklotus89898.ca |
| romm | `5.5.2` + digest | yes | git + nightly copy of the saves on the media share | https://games.lab.blacklotus89898.ca |
| sprout | commit-sha tag | yes | git | https://sprout.lab.home |
| tulip | commit-sha tag | yes | git | https://tulip.lab.home |
| uptime-kuma | `2.1.2` | yes | git | https://uptime.lab.home |
| warden | commit-sha tag | yes | git | https://warden.lab.blacklotus89898.ca/map |

Annotation truth lives on each catalog component (`homelab.io/image-pinned`,
`homelab.io/has-slo`, `homelab.io/recovery`) - this table is the human-readable view.

`Recovery: git` rebuilds the service, not its data: there are no backups (ADR 0003), except for budget, koillection, grove, chat, luanti and the RomM saves.

## Platform shape

- App-of-apps root: `bootstrap/root-app.yaml` -> everything in `apps/` reconciles automatically.
- Golden path: Backstage scaffolder template -> PR -> CI gates -> merge -> ArgoCD converges -> catalog ingests.
- CI: GitHub Actions `validate-pr.yaml` (9 jobs incl. strict TechDocs builds) + image builds on GitHub-hosted runners; Petal for cluster pipelines (Jenkins/ARC retired, ADR 0010).

## Operations

```bash
kubectl -n argocd get applications   # fleet sync status
kubectl get nodes                    # node health
```
