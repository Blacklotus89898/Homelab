# Budget, part 1: Actual, login, backup. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkboxes.

**Goal:** Actual Budget live at `https://budget.lab.home` with authentik login and a nightly encrypted backup.
**Architecture:** golden-path app (`apps/budget`, `services/budget`), laid out like RomM. Actual signs in to authentik itself, not through the gateway. A CronJob copies the data and `restic` stores it on the media share.
**Tech Stack:** Actual 26.12.0-alpine, restic 0.20.0, ArgoCD, SealedSecrets, VictoriaMetrics CRs.
**Spec:** `docs/superpowers/specs/2026-12-19-budget-design.md`
Parts 2 (`budget-glance`) and 3 (Glance cards) get their own plan once part 1 is live and has data.

## Global Constraints

- Images pinned by tag and digest. No secret in clear in git (public repo).
- Only OpenID login. Never start an empty server that has no login method.
- Nothing is applied by hand. Merge needs the owner's word.

## Review Focus

- authentik down on the first start: the pod waits, nobody can claim the server (Task 1 test).
- authentik down on a later restart: Actual still starts and open sessions work (Task 1 test).
- Media share not mounted: the job fails and alerts, it doesn't fill the worker's disk (hostPath `Directory`).
- Backup while Actual writes: SQLite backup call, not a file copy (Task 2 test).
- A restore gives back the same data (Task 2 test).

### Task 1: Actual with login

**Files:** `apps/budget/application.yaml`, `services/budget/{namespace,ca-bundle,deployment,service,pvc,route,networkpolicy,observability,sealed-oidc}.yaml`
**Produces:** Service `budget-svc:5006`, PVC `budget-data`, Secret `budget-oidc` (key `client-secret`).

- [ ] Write the manifests.
- [ ] Docker test, same UID, read-only root: no authentik → the init step does not finish; existing database → it passes.
- [ ] Docker test with a stand-in OpenID server: `/account/needs-bootstrap` says `bootstrapped: true`, only `openid`; `POST /account/bootstrap` with a password is refused.

### Task 2: Backup

**Files:** `services/budget/backup.yaml`, `services/budget/sealed-backup.yaml`
**Consumes:** PVC `budget-data`. **Produces:** restic repository, alert `BudgetBackupOld`.

- [ ] Write the CronJob and the alert.
- [ ] Docker test of both scripts as written in the manifest: two runs → two copies; restore → `account.sqlite` passes `integrity_check` and the budget file is identical.

### Task 3: Docs and lists

**Files:** `services/budget/docs/index.md`, `services/budget/mkdocs.yml`, `catalog/components/budget.yaml`, README, overview, architecture, bootstrap, ROADMAP, fleet scorecard, uptime-kuma list.

- [ ] Write them. Run yamllint, kubeconform and a server-side dry run. Open the PR; `Validate PR` green.

### Task 4: Go-live (owner, then check)

- [ ] Owner: authentik app, share folder, merge, first login (`docs/index.md`, Setup).
- [ ] Check: ArgoCD Healthy, login works, run the job once, restore it once.
