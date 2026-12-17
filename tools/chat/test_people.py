"""Add, reset, list and remove a person on the local server. Run by local.sh test."""
import os
import re
import subprocess
import sys

from smoke import Server, check

os.environ["CHAT_OWNER_PW"] = owner_pw = "owner-test-password-1"
s = Server("https://localhost:30020", True)


def people(*args, ok=True):
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "people.py"), *args], capture_output=True, text=True)
    if ok and r.returncode:
        sys.exit("FAIL  people.py %s: %s" % (args[0], r.stderr[-600:]))
    return r


def password(r):
    return re.search(r"password: (\S+)", r.stdout).group(1)


people("owner", "boss")
check("owner can log in", s.login("boss", owner_pw)[0] == 200)
first = password(people("add", "aunt"))
check("a new person can log in", s.login("aunt", first)[0] == 200)
check("the same name twice is refused", people("add", "aunt", ok=False).returncode != 0)
check("an unusable name is refused", people("add", "Aunt May", ok=False).returncode != 0)
token = s.login("aunt", first)[1]["access_token"]
second = password(people("reset", "aunt", "--owner", "boss"))
check("reset: the new password works", s.login("aunt", second)[0] == 200)
check("reset: the old password does not", s.login("aunt", first)[0] == 403)
check("reset: old devices are logged out", s.call("GET", "/_matrix/client/v3/account/whoami", token=token)[0] == 401)
check("reset: an unknown person is an error", people("reset", "nobody", "--owner", "boss", ok=False).returncode != 0)
check("list shows both", {"boss", "aunt"} <= set(people("list", "--owner", "boss").stdout.split()))
good = os.environ["CHAT_EXEC"]
os.environ["CHAT_EXEC"] = "sh -c '%s python - ; exit 1'" % good
r = people("reset", "aunt", "--owner", "boss", ok=False)
check("a connection that breaks after the change still shows the password", r.returncode != 0 and s.login("aunt", password(r))[0] == 200, r.stdout)
os.environ["CHAT_EXEC"] = good
second = password(people("reset", "aunt", "--owner", "boss"))
people("remove", "aunt", "--owner", "boss")
check("a removed person cannot log in", s.login("aunt", second)[0] == 403)
check("a person who is not the owner can do nothing", people("list", "--owner", "test1", ok=False).returncode != 0)
