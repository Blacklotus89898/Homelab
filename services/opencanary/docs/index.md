# opencanary

A decoy on `192.168.0.108`. It looks like a badly kept server, and nothing real runs on it.
Nobody has a reason to connect, so a push on the ntfy topic `security` means somebody is
looking around the network.

| Port | Pretends to be | Alerts when |
|---|---|---|
| 21 | FTP | a login is tried |
| 23 | telnet | anything connects |
| 2222 | SSH | anything connects |
| 3306 | MySQL | anything connects |
| 3389 | Windows remote desktop | a session is started |
| 5900 | VNC | a password is tried |
| 6379 | Redis | a command is sent |
| 8080 | NAS login page | the page is opened |

## When an alert arrives

1. **Was it you?** A port scanner, a new network app or a browser on `:8080` sets it off.
2. **Find the device** with the address in the alert: the router's device list, or Pi-hole.
   The address can also be a VPN friend (192.168.0.201, `wg.home`, is the WireGuard container).
3. **You don't know it, or it has no reason to do this:** take it off the network first,
   then look into it. Change passwords that were used on it, from another device.
4. Everything it tried, with guessed passwords, is in OpenObserve (namespace `opencanary`,
   kept 3 days) or `kubectl -n opencanary logs deploy/opencanary`.

## What it can't see

- Scans of other addresses or other ports. It only sees connections to the ports above.
- Attacks on the real services, or a device that only talks to the internet.

## Scorecard

| Check | Status | Notes |
|---|---|---|
| Image pinned | yes | digest, v0.9.10 |
| SLO | no, on purpose | a probe on a decoy port would be an alert; the pod checks its own listening ports |
| Recovery | git | no state |

## Test it

From any computer at home: `curl http://192.168.0.108:8080/`. A push must arrive within a few
seconds and show **that computer's** address, not 192.168.0.108.
