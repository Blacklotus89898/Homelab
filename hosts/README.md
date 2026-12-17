# Hosts outside the cluster

Config for machines ArgoCD doesn't manage, captured so a rebuild doesn't depend
on memory. Nothing here is applied automatically.

| Path | Host | Restore |
|---|---|---|
| `glance/` | Glance dashboard, Proxmox LXC 116 (192.168.0.118, `glance.home`), Docker; pages Home, Grove, Montréal, Homelab, Finance, Tech | `glance/deploy.sh` (writes `GROVE_GLANCE_TOKEN` and `NTFY_GLANCE_TOKEN` to `/root/glance/.env`, copies `glance.yml` + `docker-compose.yml`, validates, restarts); first build also needs `lab-root-ca.crt` (from `kubectl -n cert-manager get secret lab-root-ca -o jsonpath='{.data.ca\.crt}' \| base64 -d`); `docker compose up -d` |
| `proxmox/k3s-vms.md` | the two k3s VMs on Proxmox node `my` | recreate per the table (docs/bootstrap.md step 1) |
| `pihole/` | Pi-hole, Proxmox CT 107 (192.168.0.53): `dns.hosts`, `*.lab.home` wildcard, settings (secrets redacted), lists | capture with `pihole/capture.sh`, restore per `pihole/README.md` |

Glance gotchas (KB `solutions/`): `${VAR}` is expanded everywhere in the file,
comments included, and an unset one stops Glance from starting; `config:validate`
always exits 0, so read its output. Re-capture after editing on the host:
`scp root@glance.home:/root/glance/config/glance.yml hosts/glance/`.
