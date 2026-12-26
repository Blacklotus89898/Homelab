# Front-door probe (Pi-hole CT 107)

A one-minute check from outside the cluster, so an outage of the worker or the
gateway still reaches the phone. The in-cluster alert paths (vmalertmanager,
Uptime Kuma, ntfy) run on the worker and go down with it; the GitHub heartbeat
watchdog only notices when the cluster stops running jobs, not when the front
door is down (2026-12-26: `*.lab.home` was down 35 min with no alert).

| Target | URL | Up when |
|---|---|---|
| `front-door` | https://argocd.lab.home/ | any HTTP answer below 500 (through the Istio gateway) |
| `k8s-api` | https://192.168.0.112:6443/livez | any HTTP answer below 500 (401 without a token is fine) |

After 3 failed checks in a row it pushes `<target> DOWN` (priority high) to a
private ntfy.sh topic, repeats hourly while down, and pushes `<target> is back`
with the downtime. Planned reboots alert too; that is intended.

## Install or update

From a real terminal at the repo root (ssh asks for the Proxmox root password;
no standing keys, by policy):

```bash
hosts/front-door-probe/install.sh
```

It pushes `probe.sh` and the systemd timer into CT 107, enables the timer and
runs one check. The first run generates a random topic in
`/etc/front-door-probe.env` (mode 600, never in git) and prints its URL:
in the ntfy phone app, add a subscription to that topic on server `ntfy.sh`.
Anyone who knows the topic can read the alerts or post to it; they only say
which URL is down. Keep the topic out of git, issues and chat.

## Test and operate

```bash
# on the Proxmox host
pct exec 107 -- systemctl list-timers front-door-probe.timer
pct exec 107 -- journalctl -u front-door-probe --since -1h
# send a test push (uses the real topic)
pct exec 107 -- sh -c '. /etc/front-door-probe.env; curl -s -d "test from CT 107" "$NTFY_URL"'
```

Local dry run (prints instead of pushing): `DRY_RUN=1 STATE_DIR=/tmp/fdp hosts/front-door-probe/probe.sh`.
Remove: `pct exec 107 -- systemctl disable --now front-door-probe.timer`.
