# ADR 0012 — An isolated security lab behind a firewall VM on Proxmox

- **Status:** Accepted (stage 1 built 2026-12-17)
- **Date:** 2026-12-06

## Context

The operator wants to practise offensive security (Kali, vulnerable VMs, Hack The Box) on the
homelab. Today the Kali VM (106) has NICs on three networks: a tagged VLAN on `vmbr1`, the home
LAN on `vmbr0` and `vmbr3`. So a tool or target run from it is not contained: it can reach the
LAN directly.

The existing `vmbr1` carries the VLAN segments (10, 20, 30, 40, 100). The Proxmox host has an
address on each VLAN and routes between them and the LAN, with NAT. Making that bridge strict
would change running guests (containers on VLANs 20, 40 and 100), so the lab does not reuse it.

Constraints: one Proxmox node, no extra network hardware (no managed switch, no second firewall
box), no change to the IPs of existing guests, and the home internet must not depend on the lab.
Memory is the tight resource: about 64 GiB is assigned to running VMs on a 62 GiB host and swap
is nearly full, so the lab must fit in a small budget or free RAM first.

Options considered:
- **Dedicated firewall box + VLANs for every zone.** Best isolation, but needs hardware that does
  not exist here. Kept as a later upgrade.
- **Tighten the existing `vmbr1` VLANs and host firewall.** Cheap, but it touches production
  containers and the host's own routing, so a mistake can cut off guests or the node.
- **A new virtual-only bridge behind an OPNsense VM (chosen).** No new hardware, no change to
  existing guests, and the lab firewall is a normal VM that can be stopped or rolled back.

## Decision

- A new bridge `vmbr4` has **no physical port and no IP address on the host**. It is not part of
  the VLAN bridge, and the host does not route for it.
- An **OPNsense VM** has its WAN on `vmbr0` and its LAN on `vmbr4` (`192.168.66.0/24`).
- The lab Kali VM and the vulnerable targets have **one NIC each, on `vmbr4`**. Kali loses its
  LAN and `vmbr3` NICs. They share the bridge, so attacks, sniffing and reverse shells work
  without extra rules.
- The lab range avoids `10.0.0.0/8`, because Hack The Box uses `10.10.x.x` and `10.129.x.x`.
- OPNsense rules on the lab interface, in order: allow DNS to the firewall; block all private
  ranges (home LAN, Proxmox, cluster, existing VLANs); block access to the firewall's own admin;
  allow internet for the Kali address only; block and log the rest.
- Targets get no internet. The Kali internet rule is off while vulnerable targets run.
- Hack The Box runs from Kali through its VPN. No other lab VM runs while it is connected.
- Nothing in the lab holds a credential for production, and no production secret is copied in.
- Isolation is tested after every rule change: from Kali, ports on the Proxmox host and the home
  router must show `filtered`.
- Before the OPNsense VM starts, RAM is freed (a guest that is not the k3s worker is shrunk or
  stopped). The k3s worker (VM 104) is not touched.
- The procedure lives in the knowledge base (DaVinci `docs/runbooks/security-lab.md`).

## Consequences

- The lab cannot reach the home LAN, and a compromised lab VM cannot pivot to it through the
  network. A hypervisor escape is out of scope; live malware needs separate hardware.
- Kali and targets are not separated from each other, so the firewall does not see traffic
  between them. Splitting them (second bridge or VLAN) is a later step for detection practice.
- The firewall VM is another thing to back up and keep patched.
- Kali can no longer use the home LAN directly; reach it through the Proxmox console or an
  OPNsense port forward.
- The existing `vmbr1` forwarding setup is left as is and should be reviewed as its own change.
- Reopen this decision if the lab needs to reach production services, if a rule test fails, or
  when a managed switch and firewall box are added (then: VLAN zones for home, IoT, guests).

## Amendment 2026-12-17 — stage 1 as built

- Built: `vmbr4`, OPNsense 26.7 (VM 110, WAN `192.168.0.110`, LAN `192.168.66.1`) and Kali (VM 106,
  `192.168.66.10`, one NIC). Tested from Kali: internet works; the router, Pi-hole, Proxmox and both
  k3s nodes show `filtered`. Vulnerable targets (stage 2) are not built.
- IPv6 is off on `vmbr4`. Linux gives every bridge an `fe80::` address, and through it a lab VM
  could have reached the Proxmox host without passing the firewall.
- The firewall's admin page is open on the WAN to the desktop PC only. The lab cannot open it.
- No RAM had to be freed: the host used 42 of 62 GiB, and the lab takes 6.
