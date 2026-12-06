# Security lab: build and verify (ADR 0012)

Do one step at a time. Keep console access to the node, because a bridge mistake can cut off
network access.

1. **Back up** VM configs and `/etc/network/interfaces`. Check free RAM and disk
   (`free -h`, `pvesm status`).
2. **Create `vmbr1`** (no ports, no address) in the Proxmox UI, then apply.
3. **Create the OPNsense VM:** 2 vCPU, 2 GB RAM, two virtio NICs (`vmbr0`, `vmbr1`). Install from
   the console. Set LAN `192.168.66.1/24` and a strong admin password.
4. **Move Kali** to a single NIC on `vmbr1`, address `192.168.66.10`.
5. **Add the firewall rules** from ADR 0012, in order.
6. **Verify.** From Kali:
   - `curl -I https://kali.org` works.
   - `nmap -Pn -p 22,8006 <proxmox-ip>` shows filtered.
   - `nmap -Pn -p 80,443 <router-ip>` shows filtered.
   From a target: `curl` to the internet fails.
7. **Snapshot** Kali and OPNsense in a clean state.
8. Add targets one at a time. Rerun step 6 after each rule change.
