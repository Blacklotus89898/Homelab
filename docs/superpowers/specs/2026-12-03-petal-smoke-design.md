# Petal smoke test: design (draft, awaiting approval)

## Why
Connections between services have broken while every service answered "up"
(catalog API specs blocked 2026-10-14 to 11-06; ArgoCD notifications never sent).
Give Petal one LAN job that GitHub Actions cannot do, and judge Petal by it.

## Goals / non-goals
- Goal: a daily run that fails, and so pages ntfy `petal`, when a checked path is broken.
- Not: repeating Uptime Kuma or blackbox pings; paging when the whole cluster is down.
- Anti-goal: a check that passes while the thing is broken, or a token that can start pipelines.

## Approaches
1. Notification round trip only: small, no secrets, narrow.
2. Backstage check only: catches the 3-week break, needs a new token.
3. Both. **Chosen by the operator**, plus the heartbeat case.

## Design
`.petal/pipelines/smoke.yaml` in Homelab; three independent steps (one failure does not hide another).

| Step | Passes when | Secret | Does not prove |
|---|---|---|---|
| ntfy | a unique message published to topic `smoke-test` is read back | none (topics are open) | that ArgoCD or Alertmanager can send |
| catalog | `openobserve-api` and `argocd-api` definitions hold a real OpenAPI document | `backstage-smoke-token` | other Backstage plugins |
| heartbeat | newest commit on the public `heartbeat` branch is under 2h old | none | mostly duplicates the GitHub watchdog |

Wiring (Homelab):
- New Backstage static token, subject `smoke`, restricted to `catalog` read. Never reuse the
  automation token: it can use the scaffolder, so it can start pipelines.
- Sealed into `petal-secrets`; granted to repo `homelab` at `main` only.
- Schedule `47 3 * * *` UTC; bump `petal.io/config-rev`.
- Dead-man alert like `PetalNightlyValidateMissing`; line in the petal-alerts runbook.

## To verify while building
- Step containers can resolve and reach ntfy, Backstage and github.com.
- The token really is refused for catalog writes and the scaffolder. If it cannot be limited, drop the catalog step and ask.
- Backstage may keep the last good definition after a fetch starts failing. If so, the catalog
  step must also detect the processing error; prove it fails with a deliberately bad URL.
- Each step is shown to fail once before it is trusted.

## Review point
After two months: keep if it caught something or you rely on it; otherwise remove it.
