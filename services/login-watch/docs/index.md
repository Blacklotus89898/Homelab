# login-watch

Pushes to the ntfy topic `security` about SSH logins on the two cluster nodes, and about SSH and
web logins on Proxmox.

| Alert | When |
|---|---|
| Unusual login | the address never logged in here before, or it got in after 5 or more failures |
| Failed logins | 5 or more from one address within an hour; then quiet for an hour |

authentik sends its own alerts (`services/authentik/login-alerts.yaml`): 3 wrong passwords within an
hour, a login with a new browser, and a new user, token or password.

## When it alerts

1. Was it you, or one of your machines? Then do nothing. The address is known from now on.
2. A failure alert: find the device with that address (Pi-hole, router) and see what runs on it.
3. A login you can't explain: take the machine off the network and follow the runbook
   `device-compromised` in DaVinci.

## Turn on Proxmox

In the Proxmox web page, open `my` → Shell:

```sh
pveum role add LoginWatch --privs Sys.Syslog
pveum user add loginwatch@pve --comment "login-watch in k3s, reads the log"
pveum acl modify /nodes/my --users loginwatch@pve --roles LoginWatch
pveum user token add loginwatch@pve k3s --privsep 0 --expire $(date -d '+180 days' +%s)
```

Then double-click `tools/rotate/rotate.cmd` and choose `proxmox-login-watch-token.sh`. It asks for the
`value` of the last command.

## What it can't see

- Other machines (ubuntu, the laptops, the containers on Proxmox).
- Where an authentik login comes from: the gateway hides the address. "New browser" means another
  browser or system, so an intruder with the same browser as you isn't noticed.
- Successful logins on the Proxmox web page: its log doesn't say from where.
- Logins from before the start of the journal. An address that was last used longer ago counts as new.
  For Proxmox, that's every address after a restart of the pod.
- Somebody who is root on a node can stop it or clean the log. The alert about the login is out by then.
