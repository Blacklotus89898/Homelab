"""Push a message when a device looks up a site on a Pi-hole list marked "security".

Pi-hole already blocked the lookup; this only says who asked. Ads and trackers are
ignored, because their lists don't carry the mark. Standard library only.

Also reports devices that are new to Pi-hole, as a second pair of eyes for lan-watch.
"""
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

PIHOLE = os.environ["PIHOLE_URL"].rstrip("/") + "/api"
PASSWORD = os.environ["PIHOLE_APP_PASSWORD"]
NTFY_URL = os.environ["NTFY_URL"]
TOPIC = os.environ.get("NTFY_TOPIC", "security")
MARK = os.environ.get("LIST_MARK", "security")  # in the comment of the Pi-hole list
EXEMPT = set(os.environ.get("EXEMPT_IPS", "").split())  # these devices are never reported
POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "60"))
QUIET_SECONDS = 24 * 3600  # the same device and site: one push a day
LOOP = pathlib.Path("/tmp/loop")  # touched every round: the program runs
WORKING = pathlib.Path("/tmp/working")  # touched when Pi-hole answered and has a marked list
MAX_LINES = 15

session = ""


def http(url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def pihole(path):
    """GET from Pi-hole. Logs in when there is no session or it has ended."""
    global session
    for attempt in (1, 2):
        if not session:
            session = http(PIHOLE + "/auth", {"password": PASSWORD})["session"]["sid"]
        try:
            return http(PIHOLE + path, headers={"X-FTL-SID": session})
        except urllib.error.HTTPError as e:
            if e.code != 401 or attempt == 2:
                raise
            session = ""


def has_marked_list():
    return any(x["enabled"] and x["type"] == "block" and MARK in (x["comment"] or "").lower()
               for x in pihole("/lists")["lists"])


def is_dangerous(domain, cache):
    # Asks Pi-hole for every list with this name: a site can be on an ad list too.
    if domain not in cache:
        found = pihole("/search/" + urllib.parse.quote(domain, safe="") + "?partial=false")
        cache[domain] = any(x["type"] == "block" and MARK in (x["comment"] or "").lower()
                            for x in found["search"]["gravity"])
    return cache[domain]


def blocked_since(since):
    for status in ("GRAVITY", "GRAVITY_CNAME"):
        answer = pihole(f"/queries?from={int(since)}&status={status}&length=5000")
        for q in answer["queries"]:
            if q["time"] > since and q["client"]["ip"] not in EXEMPT:
                yield q


def new_devices(since, told):
    """Devices that Pi-hole saw for the first time after `since`. Pi-hole keeps the list."""
    for d in pihole("/network/devices?max_devices=1000&max_addresses=3")["devices"]:
        if EXEMPT & {x["ip"] for x in d["ips"]}:
            continue
        if d["interface"] != "lo" and d["firstSeen"] > since and d["hwaddr"] not in told:
            yield d


def push_device(device):
    ips = ", ".join(f'{x["ip"]} {x["name"]}' if x["name"] else x["ip"] for x in device["ips"])
    maker = device["macVendor"] or "maker unknown (normal for phones)"
    http(NTFY_URL, {
        "topic": TOPIC, "priority": 4, "tags": ["satellite"],
        "title": "New device seen by Pi-hole",
        "message": f'{ips or "no address"}\n{device["hwaddr"]}, {maker}\nlan-watch usually reports it '
                   "too. Not yours? Block it in the router and change the Wi-Fi password."})


def push(client, domains):
    lines = [f"{d} ({n}x)" if n > 1 else d for d, n in sorted(domains.items())]
    more = f"\n... and {len(lines) - MAX_LINES} more" if len(lines) > MAX_LINES else ""
    # Dots are broken up so that nobody opens the site by tapping it.
    sites = "\n".join(lines[:MAX_LINES]).replace(".", "[.]")
    http(NTFY_URL, {
        "topic": TOPIC, "priority": 4, "tags": ["warning"],
        "title": f"Dangerous site blocked for {client}",
        "message": f"{sites}{more}\nPi-hole blocked it. Once can be a bad link or an ad. Again and "
                   "again, or while nobody uses the device: take it off the network and look into it."})


def main():
    since, told, cache = time.time() - 300, {}, {}
    start, told_devices = time.time() - 600, set()
    print("watching", PIHOLE, flush=True)
    while True:
        LOOP.touch()
        try:
            if has_marked_list():
                WORKING.touch()
            else:
                print(f'no enabled Pi-hole list has "{MARK}" in its comment', flush=True)
            newest, per_client = since, {}
            for q in blocked_since(since):
                newest = max(newest, q["time"])
                client, domain = q["client"]["ip"], q["domain"]
                if told.get((client, domain), 0) > time.time() - QUIET_SECONDS:
                    continue
                if is_dangerous(domain, cache):
                    who = f'{q["client"]["name"]} ({client})' if q["client"]["name"] else client
                    sites = per_client.setdefault((client, who), {})
                    sites[domain] = sites.get(domain, 0) + 1
            for (client, who), domains in per_client.items():
                push(who, domains)
                told.update({(client, d): time.time() for d in domains})
                print(f"reported {len(domains)} site(s) for {who}", flush=True)
            since = newest  # only now: after an error the same lookups are read again
            for device in new_devices(start, told_devices):
                push_device(device)
                told_devices.add(device["hwaddr"])
                print(f'reported new device {device["hwaddr"]}', flush=True)
        except (OSError, ValueError, KeyError) as e:  # Pi-hole or ntfy away: next round
            print(f"will retry: {type(e).__name__}: {e}", flush=True)
        told = {k: t for k, t in told.items() if t > time.time() - QUIET_SECONDS}
        if len(cache) > 20000:
            cache.clear()
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
