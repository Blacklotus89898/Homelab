"""Push a message about failed and unusual SSH and Proxmox logins.

Unusual: a login from an address that this machine hasn't seen before, or one that comes
right after many failures. It only reads logs: the node's journal, or Proxmox's over its
API when PROXMOX_HOST is set. Standard library only.
"""
import collections
import ctypes
import hashlib
import http.client
import json
import os
import pathlib
import re
import ssl
import time
import urllib.request

NAME = os.environ["MACHINE"]
NTFY_URL = os.environ["NTFY_URL"]
TOPIC = os.environ.get("NTFY_TOPIC", "security")
JOURNAL = os.environ.get("JOURNAL", "/var/log/journal")
LIMIT = int(os.environ.get("FAILURES", "5"))  # from one address within WINDOW
WINDOW = 3600
ALIVE = pathlib.Path("/tmp/alive")  # touched when the log could be read

# A name can hold anything, also " from 1.2.3.4": so the address is read from the end.
ACCEPTED = re.compile(r"Accepted (\S+) for (.*) from (\S+) port \d+(?: ssh2.*)?$")
FAILED = [
    re.compile(r"Failed \S+ for (?:invalid user )?(.*) from (\S+) port \d+(?: ssh2.*)?$"),
    # A refused key is only visible as a connection that ends before the login.
    re.compile(r"Connection (?:closed|reset) by (?:authenticating|invalid) user (.*) (\S+) port \d+ \[preauth\]$"),
    re.compile(r"authentication failure; rhost=(?P<ip>\S+) user=(?P<user>\S*)"),  # Proxmox web page
]


class Watch:
    def __init__(self):
        self.known = set()  # addresses with an earlier login
        self.failures = collections.defaultdict(list)  # address: times
        self.told = {}  # address: time of the last push about failures
        self.pending = []  # (title, message) that ntfy hasn't accepted yet

    def line(self, text, when, live):
        """Takes one log line. Lines from before the start only teach it the addresses."""
        m = ACCEPTED.match(text)
        if m:
            how, user, ip = m.groups()
            failed = len(self.recent(ip, when))
            if live and (ip not in self.known or failed >= LIMIT):
                why = f"after {failed} failed tries" if failed >= LIMIT else "first time from this address"
                self.pending.append((f"Unusual login on {NAME}",
                                     f"{clean(user)} from {ip} ({clean(how)}), {why}.\nNot you? Take {NAME} off the "
                                     "network and follow the runbook device-compromised."))
            self.known.add(ip)
            return
        for pattern in FAILED:
            m = pattern.search(text) if "rhost" in pattern.pattern else pattern.match(text)
            if not m:
                continue
            user, ip = (m["user"], m["ip"]) if "ip" in m.groupdict() else m.groups()
            ip = ip.removeprefix("::ffff:")
            self.failures[ip] = self.recent(ip, when) + [when]
            if live and len(self.failures[ip]) >= LIMIT and self.told.get(ip, 0) < when - WINDOW:
                self.told[ip] = when
                self.pending.append((f"Failed logins on {NAME}",
                                     f"{len(self.failures[ip])} from {ip} within an hour, last as {clean(user)}.\n"
                                     "Not you? Find that device and take it off the network."))
            return

    def recent(self, ip, when):
        return [t for t in self.failures.get(ip, []) if t > when - WINDOW][-1000:]

    def push(self):
        while self.pending:
            title, message = self.pending[0]
            body = {"topic": TOPIC, "priority": 4, "tags": ["key"], "title": title, "message": message}
            request = urllib.request.Request(NTFY_URL, json.dumps(body).encode())
            urllib.request.urlopen(request, timeout=15).close()
            print("reported:", title, "|", message.splitlines()[0], flush=True)
            self.pending.pop(0)
        now = time.time()
        for ip in [ip for ip in self.failures if not self.recent(ip, now)]:
            del self.failures[ip]


def clean(text):
    return "".join(c if c.isprintable() else "?" for c in text)[:60] or "(no name)"


def journal():
    """Yields (time, message) of sshd from the node's journal, and None after a quiet minute."""
    lib = ctypes.CDLL("libsystemd.so.0")
    handle = ctypes.c_void_p()

    def call(name, *args):
        result = getattr(lib, name)(handle, *args)
        if result < 0:
            raise OSError(-result, f"{name}: {os.strerror(-result)}")
        return result

    result = lib.sd_journal_open_directory(ctypes.byref(handle), JOURNAL.encode(), 0)
    if result < 0:
        raise OSError(-result, f"cannot open {JOURNAL}")
    # _COMM is set by journald itself: other programs can't pretend to be sshd.
    for match in (b"_COMM=sshd", b"_COMM=sshd-session"):
        call("sd_journal_add_match", match, ctypes.c_size_t(len(match)))
    call("sd_journal_seek_head")
    while True:
        if call("sd_journal_next") == 0:
            yield None
            call("sd_journal_wait", ctypes.c_uint64(60_000_000))
            continue
        data, size, stamp = ctypes.c_void_p(), ctypes.c_size_t(), ctypes.c_uint64()
        call("sd_journal_get_realtime_usec", ctypes.byref(stamp))
        if lib.sd_journal_get_data(handle, b"MESSAGE", ctypes.byref(data), ctypes.byref(size)) < 0:
            continue
        text = ctypes.string_at(data, size.value).removeprefix(b"MESSAGE=")
        yield stamp.value / 1e6, text.decode(errors="replace")


def proxmox():
    """Yields (time, message) of sshd and the web page from Proxmox, and None after each round."""
    host, node = os.environ["PROXMOX_HOST"], os.environ["PROXMOX_NODE"]
    wanted = os.environ["PROXMOX_CERT_SHA256"].replace(":", "").lower()
    token = os.environ["PROXMOX_TOKEN"]
    context = ssl.create_default_context()  # its certificate is its own: compared below instead
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    since, before = int(time.time()) - 300, set()
    while True:
        now = int(time.time())
        try:
            lines = ask(host, context, wanted, token,
                        f"/api2/json/nodes/{node}/journal?since={since}&until={now}")
        except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
            print(f"will retry: {type(e).__name__}: {e}", flush=True)
            time.sleep(60)
            continue  # the next round starts where this one did
        for line in lines:
            m = re.search(r"\s(?:sshd|sshd-session|pvedaemon)\[\d+\]: (.*)$", line)
            if m and line not in before:  # rounds can overlap by a second
                yield now, m[1]
        since, before = now, set(lines)
        yield None
        time.sleep(60)


def ask(host, context, wanted, token, path):
    connection = http.client.HTTPSConnection(host, 8006, timeout=30, context=context)
    try:
        connection.connect()
        if hashlib.sha256(connection.sock.getpeercert(True)).hexdigest() != wanted:
            raise ValueError("Proxmox shows another certificate; the token was not sent")
        connection.request("GET", path, headers={"Authorization": f"PVEAPIToken={token}"})
        answer = connection.getresponse()
        if answer.status != 200:
            raise ValueError(f"Proxmox answered {answer.status} {answer.reason}")
        return json.load(answer)["data"]
    finally:
        connection.close()


def main():
    watch, source = Watch(), proxmox if "PROXMOX_HOST" in os.environ else journal
    start = time.time() - 300  # what happened during a restart still counts
    print("watching", NAME, flush=True)
    while True:
        try:
            for item in source():
                if item:
                    watch.line(item[1], item[0], live=item[0] >= start)
                else:
                    ALIVE.touch()
                    try:
                        watch.push()
                    except OSError as e:  # ntfy is away: next round
                        print(f"will retry: {e}", flush=True)
        except OSError as e:  # the journal can't be read
            print(f"will retry: {e}", flush=True)
            start = max(start, time.time() - 300)
            time.sleep(60)


if __name__ == "__main__":
    main()
