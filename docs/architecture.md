# Homelab Architecture

Full architectural picture of the cluster, rendered with [Mermaid](https://mermaid.js.org).
Pair with the [README](../README.md) for operational commands and known issues.

- [Cluster overview](#cluster-overview)
- [GitOps flow (app-of-apps)](#gitops-flow)
- [Sync waves](#sync-waves)
- [CI/CD flows](#cicd-flows)
- [Petal pipeline run (end to end)](#petal-pipeline-run)
- [Observability](#observability)
- [Traffic and network](#traffic-and-network)
- [Secrets flow](#secrets-flow)

---

## Cluster overview

Two nodes. The control plane is cordoned (`SchedulingDisabled`) — every workload lands on
`k3s-worker-01`, so every container has resource limits (CI enforces them) and DinD is sized carefully.

```mermaid
flowchart TB
  subgraph net["LAN 192.168.0.0/24"]
    USER["Users / browser"]
    GH["GitHub<br/>Blacklotus89898"]
  end

  subgraph debian["node: debian — control-plane (SchedulingDisabled)"]
    K3SAPI["k3s API server"]
  end

  subgraph worker["node: k3s-worker-01 (192.168.0.x) — all workloads"]
    direction TB
    subgraph argons["namespace: argocd"]
      ARGO["ArgoCD server<br/>+ app-of-apps controller<br/>NodePort 31991"]
    end
    subgraph ss["namespace: sealed-secrets"]
      SSC["sealed-secrets controller"]
    end
    subgraph cm["namespace: cert-manager"]
      CM["cert-manager<br/>local CA (lab-ca)"]
    end
    subgraph istio["namespace: istio-system + istio-cni"]
      ZTUN["ztunnel (L4 mesh)"]
      ICNI["istio-cni (k3s CNI paths)"]
      GW["istio-gateway<br/>front door :80/:443<br/>*.lab.home"]
    end
    subgraph monitoring["namespace: monitoring (ambient)"]
      OTEL["OTel collector<br/>logs + kubeletstats"]
      VMS["VictoriaMetrics stack (2026-09-29)<br/>vmagent · vmsingle · vmalert<br/>vmalertmanager · Grafana :30300"]
      OC["OpenCost :30330<br/>cost/capacity view<br/>(queries vmsingle)"]
      NTFY["ntfy (in-cluster, https via gateway)<br/>topic homelab-alerts"]
      KUMA["uptime-kuma :30320"]
    end
    subgraph oo["namespace: openobserve (ambient)"]
      OO["OpenObserve<br/>SQLite single-node<br/>20Gi PVC · NodePort 30500"]
    end
    subgraph bs["namespace: backstage — NOT in mesh"]
      BACK["Backstage 1.53.0<br/>custom ghcr image<br/>canary via Argo Rollouts"]
      PG["PostgreSQL<br/>PVC data-backstage-postgresql-0"]
    end
    subgraph petalns["namespace: petal — NOT in mesh"]
      PP["petal<br/>API + UI + scheduler + step-runner<br/>NodePort 30990"]
      PDIND["petal-dind sidecar<br/>(fuse-overlayfs)"]
      PSTEP["pipeline step containers<br/>(siblings inside DinD)"]
      PGIT["git-sync sidecar"]
    end
    subgraph svcs["ambient service namespaces"]
      LINK["linkding :30090"]
      KAV["kavita :30050<br/>hostPath VirtioFS"]
      ABS["audiobookshelf :30030"]
    end
    subgraph own["one namespace each — NOT in mesh"]
      OWN["warden · tulip · sprout<br/>grove · mtl · paste<br/>budget · koillection · glance · element · bashboard"]
      ROMM["romm + MariaDB<br/>games on VirtioFS"]
      LUA["luanti<br/>game server, UDP :30000"]
      BUR["burrow<br/>browser games, :30010"]
      CHAT["chat<br/>Matrix server, :30020"]
    end
    LP["StorageClass: local-path<br/>PVCs live here"]
  end

  AUTH["authentik :30080<br/>(GitOps-adopted 2026-10-01)"]

  USER -->|"https://*.lab.home"| GW --> ARGO & BACK & OO & LINK & KAV & ABS & PP & OWN & ROMM & BUR
  USER -->|"UDP"| LUA
  PP --- PDIND --- PSTEP
  PGIT --> PP
  BACK --- PG
  OTEL --> OO
  LINK & KAV & ABS -.-> ZTUN
  LP --- worker
```

---

## GitOps flow

The [root Application](../bootstrap/root-app.yaml) reads `apps/` recursively over HTTPS.
It reconciles child Applications and the [staging ApplicationSet](../apps/staging/applicationset.yaml).
The ApplicationSet controller generates an Application for each listed overlay.

```mermaid
flowchart LR
  DEV["git push"] --> REPO["GitHub<br/>Blacklotus89898/Homelab"]
  REPO -->|HTTPS| ROOT["Root Application<br/>apps/ recursive"]
  ROOT --> APPS["Child Applications"]
  ROOT --> SET["staging-overlays ApplicationSet"]
  SET --> STAGE["Generated staging Applications"]
  STAGE --> OVER["environments/staging overlays"]
  OVER --> SYNC
  APPS -->|"native Helm chart<br/>argocd, istio,<br/>backstage, otel, cert-manager,<br/>sealed-secrets"| CHARTS["Upstream Helm repos"]
  APPS -->|"git source"| LOCAL["This repo:<br/>services/* (one folder<br/>per service)<br/>infrastructure/namespaces"]
  CHARTS & LOCAL --> SYNC["ArgoCD sync<br/>desired state to cluster"]
  SYNC --> K8S["k3s cluster"]
```

Adding a service = `apps/<name>/` + `services/<name>/` (which holds its namespace) — the root
app picks it up on the next sync. See `guides/onboarding-a-service.md`.

---

## Sync waves

The root app applies the [child manifests](../apps/) in sync-wave order.
The annotation belongs to the Application or ApplicationSet. Unannotated objects
use wave 0. This orders the root sync and does not guarantee workload readiness.

```mermaid
flowchart TB
  Wm10["−10 · argocd"] --> Wm5["−5 · namespaces"]
  Wm5 --> Wm4["−4 · sealed-secrets · cert-manager · gateway-api"]
  Wm4 --> Wm3["−3 · istio · cluster-dns · victoria-metrics-infra"]
  Wm3 --> Wm2["−2 · istio-gateway · otel-operator · victoria-metrics"]
  Wm2 --> Wm1["−1 · openobserve · ntfy · uptime-kuma<br/>heartbeat · argo-rollouts · pod-cleanup"]
  Wm1 --> W0["0 · gateways · platform-observability · opencost<br/>authentik · petal · tulip · warden · backstage-k8s-rbac<br/>kavita · linkding · audiobookshelf · blackbox-exporter<br/>kube-bench · node-prune · staging-overlays"]
  W0 --> W1["1 · backstage · sprout · grove · mtl · paste<br/>romm · luanti · burrow · chat · budget · koillection · glance · element · bashboard<br/>opencanary · lan-watch · dns-watch · login-watch"]
```

Namespaces carry their Istio ambient label at creation time (wave -5) so pods in
enrolled namespaces never start outside the mesh.

---

## CI/CD flows

Two build/trigger paths: GitHub-hosted runners do repo CI and build container images;
Petal runs pipelines that need the cluster. Jenkins and the ARC on-cluster runners were
retired 2026-10-23 ([ADR 0010](adr/0010-retire-jenkins-and-arc.md) — reactivation runbooks
in `runbooks/`).

```mermaid
flowchart TB
  subgraph gh["GitHub Actions (GH-hosted runners)"]
    BB["build-backstage.yaml<br/>backstage/** changed"] -->|"buildx + trivy"| GHCRB["ghcr.io/blacklotus89898/backstage<br/>latest + sha (public)"]
    BP["build-petal.yaml (Petal repo)<br/>go test → buildx + trivy"] --> GHCRP["ghcr.io/blacklotus89898/petal<br/>latest + sha"]
    RP["auto-release.yml<br/>weekly, from commits"] --> REL["tag vX.Y.Z → GitHub Release"]
  end

  subgraph petalflow["Petal triggers (Petal repo)"]
    WH["petal-trigger.yaml<br/>signed webhook on push (dormant)"] --> PAPI["POST /api/triggers/github<br/>HMAC-SHA256 verified"]
    CRON["cron schedules<br/>minute-bucket dedup"] --> POOL["petal run queue<br/>(SQLite dedup)"]
    MAN["manual trigger via UI"] --> PAPI2["POST /api/runs"]
  end

  GHCRB -->|"imagePullPolicy: Always"| BSDEPLOY["Backstage canary<br/>(workloadRef Rollout:<br/>50% → SLO analysis → pause → 100%)"]
  GHCRP --> PETALDEPLOY["Petal deploy (ArgoCD)"]
```

### Golden path (Backstage scaffolder → running service)

`templates/homelab-service/` turns "new service" into one Create action in the
portal: it publishes `apps/<name>/` (ArgoCD Application + ns + LimitRange),
`services/<name>/` (Deployment + Service + probes + SLO boilerplate) and
`catalog/components/<name>.yaml` as a PR. CI (`Validate PR`) gates the PR; the
merge triggers ArgoCD convergence; the catalog ingests the component via one
static wildcard location (`catalog/components/*.yaml` — a github provider was
tried and rejected; see KB `solutions/backstage-golden-path.md`). Security and
SLO defaults are baked into the skeleton, not opt-in.

Every service in the catalog also carries a TechDocs set
(`services/<name>/mkdocs.yml` + `docs/`) and three scorecard annotations —
`homelab.io/image-pinned`, `homelab.io/has-slo`, `homelab.io/recovery` —
computed from repo facts. The umbrella `homelab-platform` component's doc
holds the fleet-wide rollup table; CI strict-builds every mkdocs site on
push to main.

The upgrade golden path is the staging rehearsal lane:
`apps/staging/applicationset.yaml` (list generator) stamps the kustomize
overlays under `environments/staging/<app>/` into side namespaces — stateless
(PVC stripped, emptyDir stands in), ClusterIP-only, probed by a separate
`staging-front-doors` VMProbe so a rehearsal can't burn the prod SLO budget.
A candidate's digest goes into the overlay's `images:` block first; promotion
copies the same reference into the base deployment. First full cycle:
linkding 1.46.2 → 1.47.0 (2026-10-14). CI renders and kubeconform-validates
every overlay. KB: `solutions/staging-rehearsal.md`.

---

## Petal pipeline run

The core principle: **Petal decides and remembers; Docker runs; YAML describes.**
Every trigger funnels into one deduplicated queue (SQLite, unique `dedup_key`), a
small worker pool executes runs via the first-party step-runner (ADR 0002 — it
superseded the original Dagger-engine executor), and every state change lands in
the append-only event log.

```mermaid
sequenceDiagram
  autonumber
  participant T as Trigger (UI / webhook / cron)
  participant API as petal API
  participant DB as SQLite registry (PVC)
  participant Pool as worker pool
  participant SR as step-runner (Docker API client)
  participant D as DinD sidecar (step containers)
  participant Reg as Container registry

  T->>API: run request
  API->>DB: Enqueue (dedup_key unique — at-least-once triggers fire once)
  API->>DB: event: queued
  Pool->>DB: ClaimNext (atomic tx)
  Pool->>DB: event: started
  Pool->>SR: Execute(run)
  SR->>SR: load .petal/pipelines/<name>.yaml from git-synced workdir
  SR->>SR: snapshot repo → /data/work/<run_id> (per-run workspace)
  loop each step, sequential fail-fast
    SR->>D: pull image → create container (run: sh -eu, /src bind-mounted)
    D->>Reg: pull step image (layer cache on PVC)
    SR->>D: stream stdout/stderr → /data/logs/<run_id>/<step>.log
    SR->>DB: events: step.started / step.finished (exit code)
  end
  SR->>SR: read output files → JSON
  SR-->>Pool: Result {status, output}
  Pool->>DB: Finish + event: output
  Note over DB: full audit trail: trigger → run → per-step events
```

Step containers are **plain siblings in the DinD sidecar**: petal talks the
Docker Engine API to the `petal-dind` privileged sidecar
(`DOCKER_HOST=tcp://127.0.0.1:2375`, fuse-overlayfs storage driver) — the same
DinD pattern the (retired) ARC runners used. No engine, no SDK, no docker CLI.

---

## Observability

Two stacks, split by disk cost (see `docs/ROADMAP.md` standing constraints):

- **Logs**: OTel collector → OpenObserve (SQLite single-node, 20Gi PVC, 3-day retention since 2026-10-15 — v0.14.6 panics at boot below a 3-day floor, `:30500`). Traces (Petal Phase C) are the next leg.
- **Metrics + alerting** (2026-09-29, VictoriaMetrics single-binary — NOT kube-prometheus-stack): vmagent scrapes → vmsingle (PVC capped 8Gi, 30d retention) → Grafana `:30300`. vmalert rules (OOMKill, disk >80%, node NotReady etc.) fire via vmalertmanager → **ntfy** (`ntfy.monitoring.svc`), topic `homelab-alerts` (max 3 per alert, send_resolved; structural false-positives blackholed). E2E-verified.
- **Front-door SLOs** (2026-10-08): blackbox-exporter probes configured HTTP targets, every 30s via VMProbes (job `front-doors`). A second job, `gateway-front-doors`, checks the whole path through DNS, the gateway and TLS. `public-sites` checks the two Cloudflare sites from `lotus-sites`. `staging-front-doors` tracks rehearsals separately. New services declare their own probes in `services/<name>/observability.yaml`. Luanti's probe sees its server process, not the UDP path. `VmRule front-door-slo` tracks a 99%/30d availability objective plus p99 latency <1s, and pages multiwindow burn-rate alerts (14.4× fast-burn critical, 6× slow-burn warning, hard-down critical) on the same ntfy topic. vmalert/vmagent pick up any-namespace VM CRs automatically (`selectAllByDefault`). The same `probe_success` is also the **canary gate** for Backstage (see below) — SLOs and progressive delivery share one measurement system.
- **Cost/capacity view** (2026-10-13, OpenCost): one pod in `monitoring` (exporter + UI containers) queries **vmsingle directly** as its Prometheus datasource — no second TSDB, no PVC, ~1G of images. Shadow-cloud pricing lives in git (`customPricing.costModel`) so the numbers survive restarts: the frame is "what would this cluster cost on public cloud" (~$5.5/day at on-demand rates). UI on `:30330`; API + MCP ports are auto-assigned NodePorts. Known benign log noise: the exporter looks for Kubecost's network-egress metrics, which we don't collect (egress priced $0) — it logs a warn and continues.
- **Backstage canary** (2026-10-13, Argo Rollouts — workloadRef, no mesh): ArgoCD has no helm post-renderer, so `services/backstage/rollout.yaml` *adopts* the chart's Deployment instead of replacing it — the chart stays the single pod-template source (bump the image/env/probes there), the Rollout owns the pods and runs the dance on every template change: `setWeight 50` (1:1 replica-ratio split behind the existing Service), background AnalysisRun against `front-door-success-rate` (avg probe_success ≥ 0.9, abort = auto-rollback), 5m pause, promote. The chart Deployment itself is pinned at `replicas: 0` — a pod-less template shell (git-enforced; serving replicas live on the Rollout alone). petal is excluded: single SQLite writer on RWO PVC.
- **Quarterly drills** (2026-10-13): a git-tracked **kube-bench** CronJob (kube-system, 04:23 UTC on the 14th of Jan/Apr/Jul/Oct) runs the CIS k3s-cis-1.9 benchmark on the control-plane node and posts its summary line to the same ntfy topic — findings are data (`--exit-code 0`), so a completed scan never pages as an outage. First baseline (2026-10-13): 32 PASS / 28 FAIL / 56 WARN / 14 INFO, triaged in `runbooks/kube-bench-cis-drill.md` (mostly k3s embedded-flag false-positives). The **restore drill** is a git-rebuild rehearsal (repo = source of truth; no backup product by user decision): git↔live parity + floating-workload sweep per `runbooks/cluster-rebuild-from-git.md`. Blameless postmortems file under `runbooks/postmortem-*.md`.
- **Security alerts** (2026-12-17, ntfy topic `security`): **opencanary** is a decoy on the worker that pushes when somebody touches its fake services; **lan-watch** pushes when an unknown device joins the LAN or another device claims the router's address; **dns-watch** pushes when Pi-hole blocked a known dangerous site, with the device that asked. **login-watch** and authentik itself push about failed and unusual logins. They all only warn, they block nothing. Reading any ntfy topic needs a login.

Two more paging paths land on the same topic (`homelab-alerts`): **uptime-kuma** `:30320` (external prober for NodePorts + control-plane TCP 6443) and **ArgoCD notifications** (on-sync-failed / on-health-degraded, global subscription) — one phone subscription covers everything. The cluster-down gap is closed by a **dead-man switch** (E2E-verified 2026-10-15): the `cluster-heartbeat` CronJob (ns heartbeat, 2×/h) pushes to the orphan `heartbeat` branch on GitHub, and a GitHub Actions watchdog (hourly) opens a "Cluster dark?" issue if the branch goes >2h stale — the only page path that survives the whole cluster being down. The vmalertmanager message body is raw JSON — a formatting bridge is a Phase 2 roadmap item.

```mermaid
flowchart LR
  subgraph sources["Cluster"]
    PODS["pod logs"]
    KUBE["kubeletstats + node_exporter metrics"]
    HB["cluster-heartbeat cron<br/>ns heartbeat · 2×/h"]
  end
  subgraph mon["namespace: monitoring"]
    COLL["OTel collector"]
    BBX["blackbox-exporter<br/>front doors · 30s"]
    BBX --> VMA["vmagent"] --> VMS["vmsingle<br/>8Gi cap · 30d"]
    VMS --> GRAF["Grafana :30300"]
    VMS --> OCST["OpenCost :30330<br/>cost view"]
    VMAL["vmalert rules"] --> VMM["vmalertmanager"]
  end
  subgraph oons["namespace: openobserve (ambient)"]
    OO["OpenObserve<br/>20Gi PVC · :30500"]
  end
  BBX -->|public-sites| CF["Cloudflare Workers<br/>home and portfolio"]
  subgraph gh["GitHub (outside the cluster)"]
    BR["orphan heartbeat branch"]
    WD["watchdog workflow · hourly :23"]
    ISS["page issue → GitHub notifications"]
  end
  NTFY["ntfy (in-cluster, https via gateway)<br/>topic homelab-alerts"]
  KUMA["uptime-kuma :30320<br/>(external prober)"]
  ARGN["ArgoCD notifications<br/>sync-failed / degraded"]
  PHONE["Phone (ntfy app)"]
  PODS --> COLL --> OO
  KUBE --> VMA
  VMM --> NTFY
  KUMA --> NTFY
  ARGN --> NTFY
  NTFY --> PHONE
  GRAF --> PHONE
  HB -->|"git push"| BR
  WD -->|"stale >2h"| ISS
  ISS --> PHONE
```

---

## Traffic and network

**Front door (ADR 0009, 2026-10-21):** a Gateway API `Gateway` (`istio-system/lab`, class
`istio`) bound to the helm-installed Istio ingress gateway serves `*.lab.home` over HTTPS
(cert-manager local-CA wildcard) on 443 — a k3s ServiceLB LoadBalancer since traefik was
disabled 2026-10-22 — with one HTTPRoute per service: in `services/<name>/route.yaml` for newer services, in
`platform/gateways/routes.yaml` for the rest (https listener only; :80 is a catch-all 301 to https).
Services that need a login get authentik in front (`platform/gateways/authz.yaml`).
Luanti is the exception: game traffic is UDP, so it uses NodePort 30000 and its own accounts.
Burrow has both: the gateway, and NodePort 30010 for friends on WireGuard, so that a firewall rule can open the game alone.
Chat has only NodePort 30020, with its own public certificate (Let's Encrypt, checked over DNS), so that phones need no lab CA. Raw NodePorts (below) remain as
legacy direct paths.

```mermaid
flowchart LR
  C["LAN client<br/>https://kavita.lab.home"] -->|"Pi-hole: *.lab.home → .108"| GW["istio-gateway<br/>Gateway 'lab' · TLS *.lab.home"]
  GW -->|"HTTPRoute"| S1["kavita / linkding / grafana / ...<br/>(ambient: HBONE mTLS via ztunnel)"]
  GW -->|"HTTPRoute"| S2["argocd / petal / authentik<br/>(not enrolled: plaintext in-cluster)"]
```

Ambient enrollment and NodePorts coexist — kavita, linkding and grafana are enrolled *and*
NodePort-exposed today. The old note that "ztunnel drops unencrypted NodePort traffic"
only holds under STRICT PeerAuthentication, which is not enabled yet (ADR 0009 turns it on
per namespace once traffic arrives only via the gateway). Mesh telemetry: ztunnel / istiod /
gateway are scraped into vmsingle; Grafana has the Istio Ztunnel + Control Plane dashboards.

```mermaid
flowchart LR
  IN["LAN clients"] --> NP["NodePorts on k3s-worker-01"]
  NP --> P30000["UDP :30000 luanti"]
  NP --> P30010[":30010 burrow (friends)"]
  NP --> P30020[":30020 chat"]
  NP --> P30070[":30070 paperless (scaled to 0)"]
  NP --> P30080[":30080 authentik"]
  NP --> P30030[":30030 audiobookshelf"]
  NP --> P30050[":30050 kavita"]
  NP --> P30090[":30090 linkding"]
  NP --> P30300[":30300 Grafana"]
  NP --> P30320[":30320 uptime-kuma"]
  NP --> P30330[":30330 OpenCost UI"]
  NP --> P30500[":30500 OpenObserve"]
  NP --> P30900[":30900 Backstage"]
  NP --> P30990[":30990 Petal"]
  NP --> P30995[":30995 Tulip"]
  NP --> P31991[":31991 ArgoCD"]
  subgraph mesh["Istio ambient (L4)"]
    Z["ztunnel sidecar-less proxy<br/>mTLS between enrolled namespaces"]
  end
  audiobookshelf & kavita & linkding & openobserve & monitoring & homelab & backstage -.-> Z
```

| Namespace | In mesh? | Why |
|---|---|---|
| monitoring, openobserve, homelab, kavita, linkding, audiobookshelf | ✅ | no NodePort exposure conflict |
| backstage | ✅ | enrolled 2026-11-25 with its move to https://backstage.lab.home |
| petal | ❌ | privileged DinD sidecar |
| monitoring/uptime-kuma (pod-level opt-out) | ❌ | ztunnel completes every outbound TCP connect locally — TCP port probes from inside the mesh always read UP; probers must sit outside it (KB solutions/istio-ambient-fake-tcp-connect.md) |
| warden, tulip, sprout, grove, mtl, paste, romm, luanti, burrow, opencanary, lan-watch, dns-watch, login-watch, chat, budget, koillection, glance, element, bashboard | ❌ | not enrolled; all but warden, sprout and lan-watch (host network) have a NetworkPolicy instead |
| heartbeat | ❌ | a CronJob that only pushes to GitHub; nothing to protect in-mesh |

---

## Secrets flow

Secrets are never stored plaintext in git (two known exceptions tracked in
`todo.md`: OpenObserve's secret and the Backstage postgres password). `kubeseal`
encrypts against the controller's key; only the in-cluster controller can decrypt.

```mermaid
flowchart LR
  OP["Operator"] -->|"kubectl create secret --dry-run"| RAW["raw Secret manifest"]
  RAW -->|"pipe through kubeseal"| SEALED["SealedSecret (committed to git)"]
  SEALED -->|"git push → ArgoCD sync"| SSC["sealed-secrets controller<br/>ns: sealed-secrets"]
  SSC -->|"unseal (controller key only)"| S["Secret in target namespace"]
  S --> CONSUMERS["heartbeat (GitHub PAT)<br/>Backstage (ArgoCD token, Petal token)<br/>+ any service"]
```

Sealed secrets in the repo include the heartbeat GitHub PAT (`infrastructure/heartbeat/`)
and Backstage's ArgoCD / Petal / automation tokens (`infrastructure/backstage-k8s-rbac/`).
Rotation procedures for each are in the README.
