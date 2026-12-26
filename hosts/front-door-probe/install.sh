#!/usr/bin/env bash
# Install or update the front-door probe on Pi-hole CT 107.
#
# Run from a real terminal at the repo root (not a `!` shell): ssh asks once
# for the Proxmox root password (no standing keys, by policy).
#
#   hosts/front-door-probe/install.sh        # PVE defaults to root@192.168.0.115
#   PVE=root@proxmox.home hosts/front-door-probe/install.sh
#
# First run: generates a random ntfy.sh topic in /etc/front-door-probe.env on
# the container (mode 600, never in git) and prints it once, so you can
# subscribe to it in the ntfy phone app (server ntfy.sh). Re-runs keep it.
set -euo pipefail

PVE=${PVE:-root@192.168.0.115}
CT=${CT:-107}
dir=$(cd "$(dirname "$0")" && pwd)

tar -C "$dir" -cf - probe.sh front-door-probe.service front-door-probe.timer |
  ssh "$PVE" "CT=$CT bash -c '
set -euo pipefail
d=\$(mktemp -d); trap \"rm -rf \$d\" EXIT
tar -C \"\$d\" -xf -
x() { pct exec \"\$CT\" -- \"\$@\"; }
x sh -c \"command -v curl >/dev/null\" || { echo \"curl missing in CT \$CT\" >&2; exit 1; }
pct push \"\$CT\" \"\$d/probe.sh\" /usr/local/bin/front-door-probe --perms 755
pct push \"\$CT\" \"\$d/front-door-probe.service\" /etc/systemd/system/front-door-probe.service --perms 644
pct push \"\$CT\" \"\$d/front-door-probe.timer\" /etc/systemd/system/front-door-probe.timer --perms 644
x sh -c \"test -s /etc/front-door-probe.env || { umask 077; echo NTFY_URL=https://ntfy.sh/homelab-\\\$(head -c 18 /dev/urandom | base64 | tr -dc a-zA-Z0-9) > /etc/front-door-probe.env; echo NEW; }\"
x systemctl daemon-reload
x systemctl enable --now front-door-probe.timer
x systemctl start front-door-probe.service
x systemctl --no-pager --lines=5 status front-door-probe.service || true
echo \"--- subscribe in the ntfy app to:\"; x sh -c \". /etc/front-door-probe.env; echo \\\$NTFY_URL\"
'"
