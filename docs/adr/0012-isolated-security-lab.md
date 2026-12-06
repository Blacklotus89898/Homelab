# ADR 0012 — An isolated security lab behind a firewall VM on Proxmox

- **Status:** Proposed
- **Date:** 2026-12-06

## Context

The operator wants to practise offensive security (Kali, vulnerable VMs, Hack The Box) on the
homelab. Today every guest sits on `vmbr0`, the same network as the home LAN and the Proxmox
management interface, so a vulnerable VM or an exploited tool there is one hop from real services.

Constraints: one Proxmox node, no extra network hardware (no managed switch, no second
firewall box), no change to the IPs of existing guests, and the home internet must not depend on
the lab.

Options considered:
- **Dedicated firewall box + VLANs for every zone.** Best isolation, but needs hardware that does
  not exist here. Kept as a later upgrade.
- **Everything on `vmbr0` with host firewall rules.** Cheap, but one mistake exposes the LAN, and
  the rules sit beside production guests.
- **A virtual-only bridge behind an OPNsense VM (chosen).** No new hardware, no change to existing
  guests, and the lab firewall is a normal VM that can be stopped or rolled back.

## Decision

- `vmbr1` is a Linux bridge with **no physical port and no IP address on the host**.
- An **OPNsense VM** has its WAN on `vmbr0` and its LAN on `vmbr1` (`192.168.66.0/24`).
- Kali and the vulnerable targets have one NIC each, on `vmbr1`. They share the bridge, so
  attacks, sniffing and reverse shells work without extra rules.
- OPNsense rules on the lab interface, in order: allow DNS to the firewall; block all private
  ranges (home LAN, Proxmox, cluster); block access to the firewall's own admin; allow internet
  for the Kali address only; block and log the rest.
- Targets get no internet. The Kali internet rule is switched off while vulnerable targets run.
- Hack The Box runs from a Kali VM through its VPN. No other lab VM runs while it is connected.
- Nothing in the lab gets a credential for production, and no production secret is copied in.
- Isolation is tested after every rule change: from Kali, ports on the Proxmox host and the home
  router must show `filtered`.

## Consequences

- The lab cannot reach the home LAN, and a compromised lab VM cannot pivot to it through the
  network. A hypervisor escape is out of scope; live malware needs separate hardware.
- Kali and targets are not separated from each other, so the firewall does not see traffic
  between them. Splitting them (second bridge or VLAN) is a later step for detection practice.
- The firewall VM is another thing to back up and keep patched.
- Reopen this decision if the lab needs to reach production services, if a rule test fails, or
  when a managed switch and firewall box are added (then: VLAN zones for home, IoT, guests).
