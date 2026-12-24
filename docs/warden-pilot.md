# Homelab work for the Warden pilot

Proposed work from [Warden PR #34](https://github.com/Blacklotus89898/Warden/pull/34). Use the [pinned backlog](https://github.com/Blacklotus89898/Warden/blob/70ac42b62741ab32a8f7ae278e6d22006749973a/docs/product/BACKLOG.md) for dependencies outside this repository. Check current main and the shared tracker before claiming a ticket.

Start with synthetic replay data outside the watched GitOps application paths. Use a disposable cluster only after checking its identity. Keep all production secrets and private infrastructure details out of the fixtures. C02 covers delivery of release-bound code maps, not changes to the running cluster.

| ID | Needs | Work | Acceptance |
|---|---|---|---|
| C02 | C01 | Homelab, add synthetic app release pipeline and verified read-only bundle delivery for services/warden. Include immutable source and digest mapping. | Old and new images resolve to separate bundles. Untrusted or partial publication never activates. No new Warden network capability. |
| H01 | — | Build isolated replay fixtures for bad rollout, OOM, crash loop, image pull, DNS, pending pod, disk, certificate, database saturation and policy regression. Prefer synthetic collectors for destructive scenarios. | Two variants each, known timeline, expected evidence and forbidden conclusions. Refuse non-disposable targets. No production credentials or dependencies. |
| H02 | H01,W04 | Connect replay suite to Warden CI with fast regressions per PR and full scheduled run. Store sanitized results and demo scripts. | Reproduce an intentionally incorrect diagnosis as a failing test. Report misses, false recommendations, collection latency and resource use. |
| H03 | W01 | Rehearse journal snapshot, encrypted backup, retention pruning, restore, version migration and rollback on disposable clusters. Document what Git cannot restore. | Restore to an empty installation and compare incident counts, history, authorization and pending outcomes. Report measured data loss window and recovery time. |
| H04 | H03 | Build compatibility matrix for Kubernetes versions and managed providers, upgrade failures, alert storms and degraded dependencies. | Publish tested versions, CPU, memory, dropped events, queue bounds and p95 under documented load. Untested clouds remain explicitly unverified. |

## Handoff

Follow the repository's current contributor instructions and [handoff guide](https://github.com/Blacklotus89898/Warden/blob/70ac42b62741ab32a8f7ae278e6d22006749973a/docs/product/README.md). Claim one ticket, record the base revision and attach a failing fixture before implementing. Include test results, remaining risks and rollback instructions in the implementation PR. Keep real customer data out of version control.

See the [code map contract](https://github.com/Blacklotus89898/Warden/blob/70ac42b62741ab32a8f7ae278e6d22006749973a/docs/product/CALLTREE.md) and [pilot gates](https://github.com/Blacklotus89898/Warden/blob/70ac42b62741ab32a8f7ae278e6d22006749973a/docs/product/RELEASE.md). This document does not authorize a deployment.
