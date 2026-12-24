# budget

Expenses and a wishlist: <https://budget.lab.home>, on the home network or over WireGuard
only. It is [Actual Budget](https://actualbudget.org/docs/).

## Use it

- **Expenses:** add them by hand in an account, or import a bank file (OFX, QFX, QIF, CSV) with
  **Import** on the account page. There is no bank sync.
- **Charts:** the **Reports** page. Add, move and resize the charts there.
- **Wishlist:** make a category group named `Wishlist` (exactly that name) with one category per
  item. Give the item its price as a savings goal, put a link in the category's note, and assign
  money to it when you have some left. Savings goals are experimental in Actual: Settings →
  Experimental features.
- **Leave end-to-end encryption off** in Actual's settings. The Glance cards can't read an encrypted budget.

## Login

authentik, straight from Actual (OpenID, application `budget`), with no password login. The first
person to sign in becomes the owner of the server. Nobody else gets in unless the owner adds them in Actual.

Open to anyone on the LAN or WireGuard: the empty app shell, `/health`, `/info` and `/metrics`.
None of them contain budget data.

## Setup (once)

Do steps 1 to 3 **before** the first deploy. Without step 1 the pod waits in `Init`, and that is safe.

1. authentik → Applications → Providers → Create → **OAuth2/OpenID Provider**: name `budget`,
   authorization flow *implicit consent*, client type **Confidential**, client ID `budget`, client
   secret = the content of `~/.budget-oidc-secret` on the owner's PC, redirect URI (strict)
   `https://budget.lab.home/openid/callback`, and a **signing key** (without one, login fails).
2. Applications → Create: name and slug `budget`, provider `budget`. Bindings: your user only.
3. Media share: create the folder `budget-backup`. Save the content of `~/.budget-backup-password`
   in the password manager: without it the copies can't be opened.
4. Right after the deploy, open <https://budget.lab.home> and sign in, so that you are the owner.
5. Delete both files from the PC.

## Backup

Every night at 07:47 UTC, `backup.yaml` copies the data and stores it encrypted with
[restic](https://restic.readthedocs.io) in `budget-backup` on the media share. It keeps 14 days.
`BudgetBackupOld` alerts after 2 days without a good copy.

It is a different disk but **the same Proxmox host**: a lost host takes both. For a copy
somewhere else, use Actual's Settings → **Export data** now and then.

```bash
kubectl -n budget create job --from=cronjob/budget-backup backup-now   # a copy right now
kubectl -n budget logs job/backup-now --all-containers
```

**Restore** to a folder on a PC (Docker, the share, and the password from the password manager):

```bash
docker run --rm -it -v <share>/budget-backup:/backup -v "$PWD/restore:/out" \
  restic/restic:0.20.0 -r /backup restore latest --target /out
```

The result has `server-files` and `user-files`, the two folders of the `budget-data` volume. To put
them back, stop the app through git (`replicas: 0`), copy them into the volume as user 1001, and start it again.

**Restore tested** 2026-12-24 in a throwaway pod (both sqlite files pass `integrity_check`; same budget file and users as live). To repeat it without touching live data:
[restore test runbook](https://github.com/Blacklotus89898/Homelab/blob/main/docs/runbooks/restore-test.md).

## Operations

```bash
kubectl -n argocd get app budget          # Synced / Healthy
kubectl -n budget get pods,pvc,cronjob
kubectl -n budget logs deploy/budget
```

- **Pod stays in `Init`:** `kubectl -n budget logs deploy/budget -c wait-for-login`. An empty server
  waits until the authentik application answers. Without a login, the first visitor could take it over.
- **Upgrade:** monthly releases. Read the [release notes](https://actualbudget.org/docs/releases), take a
  backup, then set the new tag and digest in `deployment.yaml` **and** `backup.yaml` in one PR.
