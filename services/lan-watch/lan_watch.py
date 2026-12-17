"""Push a message when a device that was never seen before appears on the LAN.

Listens to ARP on one interface all the time, and asks every address once per
SWEEP_SECONDS. Standard library only. Opens no port. Writes to disk only when it
meets a new device.
"""
import ipaddress
import json
import os
import pathlib
import select
import socket
import struct
import time
import urllib.request

IFACE = os.environ["IFACE"]
SUBNET = ipaddress.ip_network(os.environ["SUBNET"])
GATEWAY = os.environ["GATEWAY"]
NTFY_URL = os.environ["NTFY_URL"]
TOPIC = os.environ.get("NTFY_TOPIC", "security")
EXEMPT = set(os.environ.get("EXEMPT_IPS", "").split())  # never asked; only heard
STATE = pathlib.Path(os.environ.get("STATE", "/data/known.json"))
ALIVE = pathlib.Path(os.environ.get("ALIVE", "/tmp/alive"))
SWEEP_SECONDS = int(os.environ.get("SWEEP_SECONDS", "300"))
BATCH_SECONDS = int(os.environ.get("BATCH_SECONDS", "60"))  # at most one push per batch
MAX_LINES = 25  # ntfy cuts messages at 4096 bytes
MAX_KNOWN = 2000  # somebody sending made-up addresses must not fill the disk

ARP = 0x0806
BROADCAST = b"\xff" * 6


def mac_text(raw):
    return ":".join(f"{b:02x}" for b in raw)


def parse_arp(frame):
    """Return (mac, ip) of the sender, or None."""
    if len(frame) < 42 or frame[12:14] != struct.pack("!H", ARP):
        return None
    htype, ptype, hlen, plen = struct.unpack("!HHBB", frame[14:20])
    if (htype, ptype, hlen, plen) != (1, 0x0800, 6, 4):
        return None
    mac, ip = frame[22:28], socket.inet_ntoa(frame[28:32])
    if ip == "0.0.0.0" or mac in (BROADCAST, b"\0" * 6):  # address probe: no IP yet
        return None
    return mac_text(mac), ip


def arp_request(own_mac, own_ip, target):
    return (BROADCAST + own_mac + struct.pack("!HHHBBH", ARP, 1, 0x0800, 6, 4, 1)
            + own_mac + socket.inet_aton(own_ip) + b"\0" * 6 + socket.inet_aton(target))


def describe(mac, ip):
    if mac.startswith("bc:24:11"):
        kind = "Proxmox guest"
    elif int(mac[1], 16) & 2:
        kind = "private address, usually a phone or laptop"
    else:
        kind = ""
    try:
        name = socket.gethostbyaddr(ip)[0]
    except OSError:
        name = ""
    if name == ip:
        name = ""
    return ", ".join(x for x in (ip, name, mac, kind) if x)


def push(title, message, priority):
    body = json.dumps({"topic": TOPIC, "title": title, "message": message,
                       "priority": priority, "tags": ["satellite"]}).encode()
    request = urllib.request.Request(NTFY_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10):
        pass


def load():
    """Return the saved state, or None on the first run. A broken file is an error."""
    return json.loads(STATE.read_text()) if STATE.exists() else None


def save(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(STATE)


def report(state, new, gateways):
    """Push what is new, then remember it. If the push fails, nothing is remembered."""
    first = state is None
    state = state or {"devices": {}, "gateway_macs": []}
    if gateways and state["gateway_macs"]:
        push("Router address answered by another device",
             f"{GATEWAY} is now claimed by {', '.join(sorted(gateways))}. Known: "
             f"{', '.join(state['gateway_macs'])}. If you didn't change the router, somebody "
             "may be redirecting your traffic. Use the VPN or mobile data until you know.", 5)
    lines = [describe(mac, ip) for mac, ip in sorted(new.items(), key=lambda x: x[1])]
    for i in range(0, len(lines), MAX_LINES):
        part = "\n".join(lines[i:i + MAX_LINES])
        if first:
            push(f"LAN watch started: {len(lines)} devices",
                 part + "\nCheck that you know them all. New ones are reported from now on.", 3)
        else:
            push("New device on your network", part + "\nNot yours? Block it in the router "
                 "and change the Wi-Fi password.", 4)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for mac, ip in new.items():
        if len(state["devices"]) < MAX_KNOWN:
            state["devices"][mac] = {"ip": ip, "first_seen": now}
    state["gateway_macs"] += sorted(gateways)
    save(state)
    return state


def main():
    state = load()
    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ARP))
    sock.bind((IFACE, ARP))
    own_mac = sock.getsockname()[4]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((GATEWAY, 9))  # sends nothing; asks the kernel for our address
        own_ip = s.getsockname()[0]
    print(f"watching {SUBNET} on {IFACE} as {own_ip}, "
          f"{len(state['devices']) if state else 0} known devices", flush=True)

    targets, next_sweep = [], 0.0
    new, gateways, next_report = {}, set(), time.monotonic() + BATCH_SECONDS
    while True:
        now = time.monotonic()
        if now >= next_sweep:
            targets = [str(h) for h in SUBNET.hosts() if str(h) not in EXEMPT | {own_ip}]
            next_sweep = now + SWEEP_SECONDS
        if targets:  # about 100 requests a second
            sock.send(arp_request(own_mac, own_ip, targets.pop()))
        if select.select([sock], [], [], 0.01 if targets else 1)[0]:
            sender = parse_arp(sock.recv(2048))
            if sender and sender[0] != mac_text(own_mac):
                ALIVE.touch()
                mac, ip = sender
                if not state or mac not in state["devices"]:
                    if len(new) < MAX_KNOWN:
                        new[mac] = ip
                if ip == GATEWAY and not (state and mac in state["gateway_macs"]):
                    gateways.add(mac)
        if now >= next_report:
            next_report = now + BATCH_SECONDS
            if new or gateways:
                try:
                    if state and len(state["devices"]) >= MAX_KNOWN:
                        new = {}
                    if new or gateways:
                        state = report(state, new, gateways)
                    print(f"reported {len(new)} devices, {len(gateways)} gateway addresses",
                          flush=True)
                    new, gateways = {}, set()
                except OSError as e:  # ntfy down: keep them and try again
                    print(f"push failed, will retry: {e}", flush=True)


if __name__ == "__main__":
    main()
