# ADR 0011 — Warden: an incident-investigation agent that reads, never writes

- **Status:** Accepted (phase 1a: no model)
- **Date:** 2026-10-27

## Context

The operator wants an agent that can debug and do SRE work on this platform
and, later, Proxmox. The parts already exist: vmalert → alertmanager → ntfy
with runbook links on alerts, a knowledge base of solved incidents (DaVinci
`docs/` + this repo's `docs/`), GitOps as the only write path, and, from
Tulip (Tulip ADR 0002 §3), a proven gate pattern: an agent's credential can
propose but never approve.

Options considered:
- **Claude Code headless or the Agent SDK in a Petal pipeline.** This reuses
  an agent loop, but it brings a Node image, a generic shell, kubectl and an
  MCP sprawl, all inside the step container next to the privileged DinD.
  The boundary would be prompt-level and hard to state.
- **A generic Kubernetes MCP server plus any agent.** The tool surface is the
  vendor's, usually with writes, exec and secrets available, filtered by
  configuration.
- **A small Go service with a fixed tool catalogue (chosen).** It fits the
  stack (Petal and Tulip are Go, SQLite, distroless). The boundary lives in
  code, RBAC and tests, and evidence collection works with no model at all,
  the way Tulip runs rules-only without a brain.

## Decision

**Warden** (`github.com/Blacklotus89898/Warden`, ns `warden`) investigates
alerts. It is built in phases, and each phase ships on its own:

| Phase | What | Status |
|---|---|---|
| 1a | Alert → deterministic evidence bundle → journal + ntfy digest (no model) | live 2026-10-28 (Warden f601223) |
| 1b | Model summary over the bundle (Messages-API tool loop, configurable base URL/model) | **on hold** (2026-11-24, see amendment) |
| 2 | Eval set: replay journaled bundles and past KB incidents, score diagnoses | |
| 3 | Fix proposals as **pull requests** (operator merges; GitOps rule intact) | building (2026-12-23, see amendment) |
| 4 | Fixed catalogue of live actions behind single-use human approval (Tulip pattern) | |
| 5 | Narrow self-approval for proven, reversible actions only | git-based form with phase 3: pre-approved rules (2026-12-23, see amendment) |

The boundary (phase 1). Each point must stay checkable in the repo:
1. **Read-only identity.** SA `warden/warden` is bound to ClusterRole
   `warden-read`: get/list on pods, pods/log, events, nodes, namespaces,
   services, endpoints, PVCs, workloads, jobs, and ArgoCD Applications.
   **Excluded: secrets, configmaps (some carry credentials), pods/exec,
   pods/attach, port-forward, and every write verb.** Verified with
   `kubectl auth can-i --as=system:serviceaccount:warden:warden` (results in
   the decision log).
2. **A fixed tool catalogue, pinned by a test.** Warden has no generic shell,
   kubectl or HTTP-fetch tool. Its only endpoints are the in-cluster API
   server, vmsingle's query API and ntfy. Nothing reaches Tulip, Petal's API,
   `/approve` or `/killswitch`, and no tool can name a Secret. The Homelab
   CLAUDE.md Tulip rules therefore hold for Warden by construction.
3. **Outputs are only the journal (append-only SQLite) and ntfy.** Inputs
   (alert labels, logs, events) are **untrusted**: juice-shop runs here, and
   any pod can write its own logs. Being read-only caps the blast radius.
   ntfy is unauthenticated on the LAN, so digests carry no raw logs.
   Excerpts are truncated and redacted; the full bundle stays in the
   journal.
4. **Rate limits are designed in.** Alertmanager re-sends every 4h and one
   outage fans out, so Warden adds a fingerprint dedup, a single worker, a
   bounded queue and a daily cap (journaled when hit).
5. **Off switch:** `WARDEN_ENABLED=false` journals the alert and does nothing
   else.
6. **The knowledge base is read-only.** git-sync mirrors DaVinci and Homelab
   `docs/` into the pod; Warden cites hits and never writes the KB. The
   write-up stays a human or Claude Code step (CLAUDE.md).
7. **Routing:** the first alertmanager child route goes to Warden with
   `continue: true`, so ntfy is unchanged. It matches only what ntfy would
   page (warning or critical, not the blackholed alerts).
8. **Proxmox is deferred.** When it comes, it uses a `PVEAuditor` token that
   the operator creates and seals.

## Consequences

- An alert on the phone is followed by a second push with the evidence
  (pod state, last logs, events, ArgoCD state, the alert's metric now, KB
  hits). Triage starts from data, not from `kubectl` on a laptop.
- Every investigation is journaled with its raw alert and bundle. That is
  phase 2's eval set, and the record a phase 4 approval would be audited
  against.
- Cost: one small pod, a git-sync sidecar and a 1Gi PVC. The worker was at
  78% disk before deploy.
- Known gap: no log store yet (OpenObserve still holds plaintext creds), so
  Warden reads current and previous container logs through the API only.
  The roadmap's VictoriaLogs move becomes a dependency for richer evidence.
- **Reopen if** a phase needs a write verb on the SA: the answer is a new ADR
  plus an approval gate, never a wider ClusterRole.

## Amendment — 2026-11-24: services view, Uptime Kuma, 1b on hold

- **Phase 1b is on hold.** The operator investigates incidents and is the
  approval step for anything a model would automate, to learn the platform
  hands-on. Warden gathers and presents evidence; it does not conclude. No
  model credential is sealed. Deterministic automation is unaffected.
- **`/services`** (Warden 59ab6e7): one row per ArgoCD-deployed namespace
  with the four golden signals over 5 minutes (traffic, 5xx share and p95 at
  the Istio gateway; CPU and memory against limits) and that service's
  Uptime Kuma monitors. Monitors that map to no namespace (Proxmox host,
  LXCs, router) are listed on their own. Routed on the gateway like `/map`
  (`/services`, `/services.json`); history graphs (6h-30d) via
  `/services/history.json` since Warden 77d1655.
- **Boundary change (§2): one new endpoint, Uptime Kuma's public status
  page.** Two fixed `GET` paths (`/api/status-page/homelab` and
  `/api/status-page/heartbeat/homelab`), no credentials: Warden sees exactly
  what any browser on the LAN sees. Pinned by
  `TestKumaReadsOnlyThePublicStatusPage`. Kuma's authenticated `/metrics`
  and socket API stay out of reach. Monitor names and messages are untrusted
  input: the page renders them as text only, and messages are redacted.

## Amendment — 2026-11-24 (2): operator console behind authentik

- **`/console`** (Warden 44db4fc, #8): where the operator investigates. Investigation
  pages (bundle, journal trail, the operator's append-only diagnosis),
  "investigate now" on a namespace/pod/node, and per namespace: what changed
  (ArgoCD deploys and failed syncs, restarts, events, alerts, diagnoses), blast
  radius from observed mesh traffic over 24h, and traffic over 1h–7d. Pushes
  link to their investigation. Warden still concludes nothing.
- **Access:** the gateway asks authentik before forwarding `/console` on
  `warden.lab.home` (Istio `ext_authz` provider `authentik` in
  `apps/istio/values.yaml`; `AuthorizationPolicy warden-console-login` in
  `platform/gateways/authz.yaml`). `/map`, `/services` and `/health` stay
  LAN-open as before.
- **Identity is verified, not asserted:** Warden takes the user from
  authentik's signed `X-Authentik-Jwt`, checked against the provider's public
  JWKS. A username header alone is ignored, so a pod calling the Service
  directly can't claim to be the operator. Every console API call needs a
  verified user, so a missing gateway policy fails closed.
- **Boundary (§2–3):** no new Kubernetes read paths; vmsingle gains range
  queries; one new fixed `GET` (authentik JWKS). The only writes are to
  Warden's own journal: an operator investigation (same read-only collectors,
  one at a time, ≥10s apart, daily-bounded, never pushed, refused when
  `WARDEN_ENABLED=false`) and a diagnosis (redacted). Writes need JSON plus
  `X-Warden-Request: 1` against CSRF.
- **Operator setup (authentik UI, once):** Applications → Providers → Create
  → Proxy Provider, name and slug `warden-console`, mode **Forward auth
  (single application)**, external host `https://warden.lab.home`, its own
  dedicated signing key (not the shared self-signed certificate). Create an Application `warden-console` with that provider,
  bind it to your user only, and add it to the **embedded outpost**. Then set
  `WARDEN_AUTH_AUDIENCE` to the provider's client ID: required, the console
  refuses every sign-in without it.

## Amendment — 2026-11-25: terminal client (k9s plugin, later a tether view)

The operator debugs from a terminal (k9s, kubectl, stern) as much as from the
browser. Warden's evidence should be one keystroke away there too.

- **Warden stays a server; the terminal side is a client.** No TUI, kubectl
  or k9s goes into Warden's image or process. A client reads Warden's HTTP
  API and hands off to the operator's own tools. Kubernetes actions taken from
  k9s run with the **operator's** kubeconfig, never Warden's SA: §1 and §2 are
  unchanged and Warden still reads, never writes.
- **Step 1: a k9s plugin** (Warden `contrib/k9s/`). On a pod, namespace or
  node: open the console there, or run "investigate now" and open the result.
  Suggested k9s runs `--readonly` by default; writes are a deliberate restart
  without it.
- **Step 2 (later): a platform view in tether** (Bubble Tea, already the
  laptop's dashboard): `/services.json`, investigations, what changed and
  blast radius, with hand-offs to `k9s --readonly -n <ns>`, `stern` and
  Grafana, and a key to append a diagnosis. Its own ADR in tether when built.
  Not a second TUI in the Warden repo.
- **Access change (amends 2026-11-24 (2)):** the gateway now also passes
  `Authorization` to authentik (`includeRequestHeadersInCheck: [cookie,
  authorization]`), so a client can sign in with HTTP Basic: the operator's
  username and an authentik **app password**. authentik still decides and
  still mints the signed `X-Authentik-Jwt` that Warden verifies; Warden's own
  code and checks are unchanged. Writes still need JSON plus
  `X-Warden-Request: 1`, and stay journal-only and rate-limited.
- **The credential:** one app password per machine, with an expiry, stored
  outside any repo (`~/.config/warden/credentials`, mode 600). It is the
  operator's identity at authentik, so it can reach any application whose
  provider accepts header authentication: enable that only on
  `warden-console`. Revoke: authentik → Directory → Tokens → delete it.
- **Operator setup (authentik UI, once):** on provider `warden-console`,
  turn on **Intercept header authentication** (Advanced protocol settings),
  then create an app password (user settings → Tokens and App passwords).
  Check: `curl -u <user>:<app password> https://warden.lab.home/console/api/whoami`
  returns your username. Without these steps the plugin's console links still
  work (they open the browser, which has its cookie); only "investigate now"
  from the terminal needs the app password.

## Amendment — 2026-12-09: credentials calendar

Warden reads a credentials inventory from a mounted file
(`services/warden/credentials.yaml`, a ConfigMap in git). It holds names, where
each credential is stored, the services it affects, and dates; never a value,
and Warden refuses unknown fields. Warden still reads no Secrets or ConfigMaps
through the Kubernetes API, so the boundary is unchanged. The calendar is at
`/console/credentials` (behind authentik). `warden_credential_days_left` drives
`CredentialDueSoon`, which goes to ntfy once a day from 14 days before a due
date and is excluded from Warden's own investigations. `TLSCertExpiringSoon`
(blackbox) covers certificates.

## Amendment — 2026-12-23: change timeline and rule checks

The evidence page shows pods, events and Argo CD state, but not what changed
recently or which objects are plainly broken. So each namespace investigation
now adds a "What changed (last 24h)" list (rollouts with the image change,
Argo CD syncs, Jobs) and five fixed-rule findings (a Service with no ready
endpoints, a PVC Pending over 5 minutes, a Deployment with nothing available or
a stalled rollout, a StatefulSet not ready, a failed Job). There is no model, no
scoring, and no "likely cause": each finding names the rule that produced it,
and the operator still writes the diagnosis.

- **Boundary change (§2): seven namespace-scoped list paths**, pinned by
  `boundary_test.go`:
  `/api/v1/namespaces/{ns}/services`, `/api/v1/namespaces/{ns}/endpoints`,
  `/api/v1/namespaces/{ns}/persistentvolumeclaims`,
  `/apis/apps/v1/namespaces/{ns}/deployments`,
  `/apis/apps/v1/namespaces/{ns}/replicasets`,
  `/apis/apps/v1/namespaces/{ns}/statefulsets`,
  `/apis/batch/v1/namespaces/{ns}/jobs`. Still refused: single objects,
  sub-resources (`scale`, `status`, `proxy`), cluster-wide lists, Secrets,
  ConfigMaps, and every write. RBAC (`warden-read`) is unchanged; it already
  granted these.
- **Pod templates carry `env` values.** Warden decodes only the fields it uses
  (container names and images, replica counts, conditions, owners, creation
  time, and the `deployment.kubernetes.io/revision` annotation; every other
  annotation is dropped while decoding). A test plants a fake secret in a
  Deployment's env and last-applied annotation and checks it never reaches the
  bundle or the ntfy digest.
- **Cost:** up to seven more GETs per namespace alert, under the existing
  per-collector timeout. Endpoints is deprecated in favour of EndpointSlices;
  moving is a later change (it needs an RBAC line).

## Amendment — 2026-12-23 (2): fix proposals as pull requests

Phase 3 starts, with a git-based form of phase 5. When an investigation's facts
match one of two fixed rules, Warden opens a one-file pull request in this repo
with the fix. A person merges it, and Argo CD applies it like any other change.
There is still no model, no scoring and no "likely cause": the PR names its rule
and the facts it matched. Design: Warden
`docs/superpowers/specs/2026-12-23-fix-proposals-design.md`.

- **Two fix kinds.** `raise-memory`: a container was OOM-killed and has a
  container memory limit; the PR raises that limit to 1.5x, rounded up to 64Mi,
  never above a ceiling (default 2Gi). `revert-image`: a Deployment's pods are
  failing after exactly one image-changing rollout in the last 24h, which came
  before the alert; the PR sets the image back to the previous revision's.
- **The cluster boundary is unchanged.** SA `warden/warden`, ClusterRole
  `warden-read` and the Kubernetes catalogue in `boundary_test.go` stay as they
  are. The only new decoded field is a pod's `ownerReferences` (to find its
  Deployment or StatefulSet). Warden still never writes to the cluster.
- **One new outbound destination:** the GitHub REST API for this repo only,
  with a fine-grained token (Contents read/write and Pull requests read/write on
  this repo, nothing else), read from a mounted Secret. The client's calls
  (read tree and files, create a branch, commit one file, open a PR, label,
  comment, read a PR) are pinned by a second test in `boundary_test.go`. Warden
  never merges, never calls GraphQL, never changes settings and never pushes to
  `main`.
- **Pre-approved rules live in git:** `services/warden/fix-rules.yaml`. Merging a
  rule is the advance approval. A matching PR gets the `warden:pre-approved`
  label; the `warden-preapproved` workflow in this repo re-checks it on its own
  (one file, only an image or a memory limit changed, the rule allows the kind
  and namespace, within the ceiling) and only then turns on auto-merge, which
  waits for the required checks. A failed check removes the label.
- **Safety rules:** one open Warden PR per kind, namespace and workload; a
  closed, unmerged PR blocks the same fix for 7 days; a pre-approved fix runs at
  most once per workload per 24h, and if the alert comes back the next fix needs
  a person; at most 5 PRs a day. `WARDEN_ENABLED=false` still means journal
  only; `WARDEN_FIX_ENABLED` defaults to false; `enabled: false` in the rules
  file stops all pre-approval.
- **Reopen if** a fix needs a cluster write, a GraphQL call, another repo, or a
  fix kind beyond these two.

## Amendment — 2026-12-30: journal retention

Point 3 says the journal is append-only. That holds for edits: rows are never
updated. Deletes are now allowed for one purpose only, retention, so a journal
on someone else's cluster doesn't grow forever. Off by default.

- **`WARDEN_RETENTION_DAYS`** (0 or unset = keep everything, as before). When
  set, Warden prunes at start and then every 24h: events older than the limit,
  and dedup keys (`seen`) older than the limit.
- **Kept forever, enforced by the database, not the caller:** the delete trigger
  refuses `operator.diagnosis`, every `fix.*` event and `journal.pruned`, and
  any event whose investigation has one of those (its alert and evidence
  bundle stay with the diagnosis or fix). The audit trail of decisions and the
  phase 2 eval set survive pruning.
- **Every prune is journaled:** a `journal.pruned` event with the cutoff and
  the counts deleted. Updates are still refused, always.
- **The file doesn't shrink.** SQLite reuses the freed pages, so the size stops
  growing instead of dropping. No `VACUUM` (it locks the journal).
- **Reopen if** retention needs to delete a diagnosis or fix record, or needs
  per-kind limits.

## Amendment — 2026-12-30 (2): webhook notifier

Point 3 lists the journal and ntfy as outputs. A third, optional one: a webhook,
so teams on Slack (or anything that takes a JSON POST) get the push.

- **Same content as ntfy:** the redacted digest and links to Warden's pages,
  under the same daily cap and storm rules. Nothing new leaves the journal.
- **One URL, chosen by the operator,** from a mounted file
  (`WARDEN_WEBHOOK_URL_FILE`), re-read per send. It is a credential (a Slack
  webhook URL is), so it never appears in a log or a journaled error.
- **Outbound rules:** `POST` only, https only (plain http only to a cluster
  `.svc`), redirects not followed. Formats: `json` and `slack`; the Slack text
  escapes `&`, `<` and `>` so alert text can't form links or mentions.
- **Still no generic fetch:** Warden never reads the webhook's response beyond
  its status code.
- **Reopen if** a notifier needs to read responses, take commands back
  (buttons that act), or reach more than one URL.

## Amendment — 2027-01-01: console identity from any signing gateway

Amendment 2026-11-24 (2) ties the console user to authentik's signed
`X-Authentik-Jwt`. Outside the homelab the gateway may be oauth2-proxy,
Pomerium, Cloudflare Access or Google IAP, each signing a JWT in its own header.

- **Where the token is:** `WARDEN_AUTH_JWT_HEADER` names the header (default
  `X-Authentik-Jwt`). `Authorization` means a `Bearer` token.
- **Who the user is:** `WARDEN_AUTH_USER_CLAIM` names a string claim (default
  `preferred_username`); empty or missing falls back to `sub`, and no value
  refuses the sign-in.
- **Checks unchanged:** RS256 or ES256 only, against one JWKS URL the operator
  sets (`WARDEN_AUTH_JWKS_URL`); `exp` and `nbf` with 60 s skew; audience
  required; issuer when set. A username header alone still counts for nothing.
- **Still one fixed `GET`:** no `.well-known` discovery, because that is a
  second fetch of a URL read from a response. Key rotation: the JWKS is cached
  10 minutes, and an unknown key ID refetches at most once a minute.
- **The homelab is unchanged:** authentik with the defaults.
- **Reopen if** Warden has to run the OIDC login itself (redirects, sessions,
  client secrets), or accept tokens from more than one issuer.
